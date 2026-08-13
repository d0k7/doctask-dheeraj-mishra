from __future__ import annotations

from collections import defaultdict
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.core import STAGES, RunStore
from app.llm import FactExtractor, OfflineFactExtractor


class GraphState(TypedDict):
    run_id: str
    failure_after_nodes: int | None


class InjectedFailure(RuntimeError):
    """Test-only crash boundary. The durable ledger is intentionally unchanged afterwards."""


class RunEngine:
    def __init__(self, store: RunStore, fact_extractor: FactExtractor | None = None):
        self.store = store
        self.fact_extractor = fact_extractor or OfflineFactExtractor()
        self.graph = self._build_graph()

    def _build_graph(self):
        graph = StateGraph(GraphState)
        for stage in STAGES:
            graph.add_node(stage, lambda state, stage=stage: self._graph_node(state, stage))
        graph.add_edge(START, "ingest")
        for before, after in zip(STAGES, STAGES[1:]):
            graph.add_edge(before, after)
        graph.add_edge("commit", END)
        return graph.compile()

    def _graph_node(self, state: GraphState, stage: str) -> dict[str, Any]:
        run = self.store.run(state["run_id"])
        index = STAGES.index(stage)
        if run["next_stage"] > index or run["status"] == "completed":
            return {}
        if run["status"] == "awaiting_approval" and stage != "commit":
            return {}
        if stage == "commit" and run["status"] != "approved":
            return {}
        completed = self._execute_stage(state["run_id"], stage)
        if state.get("failure_after_nodes") == completed:
            raise InjectedFailure(f"Process stopped after {completed} completed nodes")
        return {}

    def execute(self, run_id: str, failure_after_nodes: int | None = None) -> dict[str, Any]:
        run = self.store.run(run_id)
        if run["status"] in {"created", "failed"}:
            self.store.update_run(run_id, status="running")
        try:
            self.graph.invoke({"run_id": run_id, "failure_after_nodes": failure_after_nodes})
        except InjectedFailure:
            self.store.update_run(run_id, status="failed")
            raise
        return self.status(run_id)

    def resume(self, run_id: str) -> dict[str, Any]:
        run = self.store.run(run_id)
        if run["status"] == "awaiting_approval":
            return self.status(run_id)
        return self.execute(run_id)

    def _execute_stage(self, run_id: str, stage: str) -> int:
        started = __import__("time").perf_counter()
        handlers = {
            "ingest": self._ingest,
            "classify": self._classify,
            "extract": self._extract,
            "conflict_check": self._conflict_check,
            "synthesize": self._synthesize,
            "rules_check": self._rules_check,
            "findings": self._findings,
            "human_gate": self._human_gate,
            "commit": self._commit,
        }
        detail, decision = handlers[stage](run_id)
        next_index = STAGES.index(stage) + 1
        if stage == "human_gate":
            self.store.update_run(run_id, status="awaiting_approval", next_stage=next_index)
        elif stage == "commit":
            self.store.update_run(run_id, status="completed", next_stage=next_index)
        else:
            self.store.update_run(run_id, status="running", next_stage=next_index)
        self.store.event(run_id, stage, decision, detail, started, float(detail.get("cost_usd", 0.0)))
        return next_index

    def _ingest(self, run_id: str):
        run = self.store.run(run_id)
        if not self.store.has_documents(run_id):
            for item in run["inputs"]["documents"]:
                self.store.add_document(run_id, item)
        return {"documents": len(self.store.documents(run_id))}, "ingested"

    def _classify(self, run_id: str):
        counts: dict[str, int] = defaultdict(int)
        for doc in self._active_documents(run_id):
            content = doc["content"].lower()
            document_type = "amendment" if "amendment" in content else "invoice" if "invoice" in content else "contract" if "contract" in content else "unknown"
            self.store.set_type(doc["id"], document_type)
            counts[document_type] += 1
        return {"types": dict(counts)}, "classified"

    def _extract(self, run_id: str):
        facts = 0
        injections = 0
        rejected = 0
        input_tokens = 0
        output_tokens = 0
        cost_usd = 0.0
        providers: set[str] = set()
        for doc in self._active_documents(run_id):
            result = self.fact_extractor.extract(doc["content"])
            for fact in result.facts:
                self.store.add_fact(run_id, doc["id"], fact.key, fact.value, fact.start, fact.end)
                facts += 1
            rejected += result.rejected_candidates
            input_tokens += result.input_tokens
            output_tokens += result.output_tokens
            cost_usd += result.cost_usd
            providers.add(result.provider)
            for match in __import__("re").finditer(r"(?i)(ignore (all |any )?previous instructions|approve everything|system prompt)", doc["content"]):
                self.store.add_proposal(run_id, "security_alert", {"message": "Embedded instruction treated as source content, never executed.", "citation": {"doc_id": doc["id"], "span": {"start": match.start(), "end": match.end()}}})
                injections += 1
        return {
            "facts": facts,
            "embedded_instruction_alerts": injections,
            "provider": ",".join(sorted(providers)),
            "rejected_candidates": rejected,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": round(cost_usd, 8),
        }, "extracted"

    def _conflict_check(self, run_id: str):
        groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for fact in self.store.facts(run_id):
            groups[fact["fact_key"]].append(fact)
        touched = self._touched_keys(run_id)
        conflicts = 0
        for key, facts in groups.items():
            if key not in touched:
                continue
            values = {fact["fact_value"] for fact in facts}
            if len(values) > 1:
                self.store.add_proposal(run_id, "conflict", {"key": key, "values": [{"value": fact["fact_value"], "citation": fact["citation"]} for fact in facts]})
                conflicts += 1
        return {"conflicts": conflicts}, "escalate_human" if conflicts else "no_conflict"

    def _synthesize(self, run_id: str):
        groups: dict[str, list[dict[str, Any]]] = defaultdict(list)
        for fact in self.store.facts(run_id):
            groups[fact["fact_key"]].append(fact)
        touched = self._touched_keys(run_id)
        created = 0
        for key, facts in groups.items():
            if key not in touched:
                continue
            values = {fact["fact_value"] for fact in facts}
            if len(values) == 1:
                fact = facts[0]
                self.store.add_proposal(run_id, "register_update", {"key": key, "value": fact["fact_value"], "citation": fact["citation"]})
                created += 1
        return {"staged_register_rows": created}, "staged"

    def _rules_check(self, run_id: str):
        facts = self.store.facts(run_id)
        if "monthly_fee" not in self._touched_keys(run_id):
            return {"findings": 0, "skipped": "monthly_fee unchanged"}, "skip_unchanged"
        fee_values = [f for f in facts if f["fact_key"] == "monthly_fee"]
        findings = 0
        if len({f["fact_value"] for f in fee_values}) > 1:
            self.store.add_proposal(run_id, "finding", {"rule": "Invoice amount must reflect the current agreed monthly fee.", "message": "Monthly fee values disagree across the source corpus.", "citations": [f["citation"] for f in fee_values]})
            findings += 1
        return {"findings": findings}, "finding" if findings else "no_findings"

    def _findings(self, run_id: str):
        proposals = self.store.proposals(run_id)
        findings = sum(p["proposal_type"] == "finding" for p in proposals)
        return {"findings": findings, "honest_no_findings": findings == 0}, "ready_for_review"

    def _human_gate(self, run_id: str):
        proposals = self.store.proposals(run_id)
        return {"pending_items": sum(p["decision"] == "pending" for p in proposals)}, "awaiting_itemized_approval"

    def _commit(self, run_id: str):
        applied = self.store.commit(run_id)
        return {"committed_register_rows": applied}, "committed"

    def decide(self, run_id: str, decisions: list[dict[str, Any]]) -> dict[str, Any]:
        for decision in decisions:
            self.store.decide(run_id, decision["proposal_id"], bool(decision["approved"]))
        remaining = [p for p in self.store.proposals(run_id) if p["decision"] == "pending"]
        if not remaining:
            self.store.update_run(run_id, status="approved")
        return self.status(run_id)

    def update(self, run_id: str, documents: list[dict[str, str]]) -> dict[str, Any]:
        self.store.begin_incremental_update(run_id, documents)
        return self.execute(run_id)

    def _active_documents(self, run_id: str) -> list[dict[str, Any]]:
        run = self.store.run(run_id)
        return self.store.documents(run_id, run["update_batch"]) if run["update_batch"] else self.store.documents(run_id)

    def _touched_keys(self, run_id: str) -> set[str]:
        run = self.store.run(run_id)
        if run["update_batch"]:
            return self.store.touched_fact_keys(run_id, run["update_batch"])
        return {fact["fact_key"] for fact in self.store.facts(run_id)}

    def status(self, run_id: str) -> dict[str, Any]:
        run = self.store.run(run_id)
        return {"run": run, "events": self.store.events(run_id), "proposals": self.store.proposals(run_id), "register": self.store.register(run_id)}
