from __future__ import annotations

from collections import defaultdict
from typing import Any, TypedDict

from langgraph.graph import END, START, StateGraph

from app.core import STAGES, RunStore
from app.llm import FactExtractor, OfflineFactExtractor


class GraphState(TypedDict):
    run_id: str
    failure_after_nodes: int | None
    route: str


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
        graph.add_edge("ingest", "classify")
        graph.add_conditional_edges(
            "classify",
            lambda state: state.get("route", "continue"),
            {"continue": "extract", "skip_unknown": "extract"},
        )
        graph.add_conditional_edges(
            "extract",
            lambda state: state.get("route", "continue"),
            {"continue": "conflict_check", "escalate_human": "human_gate"},
        )
        graph.add_edge("conflict_check", "synthesize")
        graph.add_edge("synthesize", "rules_check")
        graph.add_conditional_edges(
            "rules_check",
            lambda state: state.get("route", "continue"),
            {"continue": "findings", "skip_unchanged": "human_gate"},
        )
        graph.add_edge("findings", "human_gate")
        graph.add_edge("human_gate", "commit")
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
        return {"route": self.store.events(state["run_id"])[-1]["decision"]}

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
        unknown_documents = []
        for doc in self._active_documents(run_id):
            content = doc["content"].lower()
            document_type = "amendment" if "amendment" in content else "invoice" if "invoice" in content else "contract" if "contract" in content else "unknown"
            self.store.set_type(doc["id"], document_type)
            counts[document_type] += 1
            if document_type == "unknown":
                citation = {"doc_id": doc["id"], "span": {"start": 0, "end": len(doc["content"])}}
                self.store.add_proposal(
                    run_id,
                    "classification_gap",
                    {
                        "message": "This source could not be classified safely and was not extracted.",
                        "citation": citation,
                    },
                )
                for match in __import__("re").finditer(r"(?i)(ignore (all |any )?previous instructions|approve everything|system prompt)", doc["content"]):
                    self.store.add_proposal(
                        run_id,
                        "security_alert",
                        {
                            "message": "Embedded instruction treated as source content, never executed.",
                            "citation": {"doc_id": doc["id"], "span": {"start": match.start(), "end": match.end()}},
                        },
                    )
                unknown_documents.append(doc["filename"])
        return {"types": dict(counts), "unknown_documents": unknown_documents}, "skip_unknown" if unknown_documents else "continue"

    def _extract(self, run_id: str):
        facts = 0
        injections = 0
        rejected = 0
        input_tokens = 0
        output_tokens = 0
        cost_usd = 0.0
        providers: set[str] = set()
        supported_documents = [doc for doc in self._active_documents(run_id) if doc["document_type"] != "unknown"]
        for doc in supported_documents:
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
        if not facts:
            for doc in supported_documents:
                citation = {"doc_id": doc["id"], "span": {"start": 0, "end": len(doc["content"])}}
                self.store.add_proposal(
                    run_id,
                    "extraction_gap",
                    {
                        "message": "No supported facts were extracted from this source. Review it before treating the run as complete.",
                        "citation": citation,
                    },
                )
        return {
            "facts": facts,
            "embedded_instruction_alerts": injections,
            "provider": ",".join(sorted(providers)),
            "rejected_candidates": rejected,
            "input_tokens": input_tokens,
            "output_tokens": output_tokens,
            "cost_usd": round(cost_usd, 8),
        }, "escalate_human" if not facts else "continue"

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
        rules = self.store.run(run_id)["inputs"].get("rules", [])
        if not rules:
            return {"findings": 0, "skipped": "no user-supplied rules"}, "skip_unchanged"
        touched = self._touched_keys(run_id)
        findings = 0
        evaluated = 0
        skipped = []
        for rule in rules:
            fact_key = rule["fact_key"]
            if rule["mode"] != "required" and fact_key not in touched:
                skipped.append(rule["id"])
                continue
            evaluated += 1
            matching_facts = [fact for fact in facts if fact["fact_key"] == fact_key]
            citations = [fact["citation"] for fact in matching_facts]
            if rule["mode"] == "consistent" and len({fact["fact_value"] for fact in matching_facts}) > 1:
                self.store.add_proposal(
                    run_id,
                    "finding",
                    {
                        "rule_id": rule["id"],
                        "rule": rule["description"],
                        "message": f"{fact_key} has conflicting values across the source corpus.",
                        "citations": citations,
                    },
                )
                findings += 1
            if rule["mode"] == "required" and not matching_facts:
                self.store.add_proposal(
                    run_id,
                    "finding",
                    {
                        "rule_id": rule["id"],
                        "rule": rule["description"],
                        "message": f"No supported {fact_key} fact was found in the active source batch.",
                        "citations": citations,
                    },
                )
                findings += 1
        if not evaluated:
            return {"findings": findings, "skipped_rules": skipped}, "skip_unchanged"
        return {"findings": findings, "evaluated_rules": evaluated, "skipped_rules": skipped}, "continue"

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
