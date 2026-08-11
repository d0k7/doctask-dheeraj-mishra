import { useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

type Proposal = { id: string; proposal_type: string; decision: string; payload: Record<string, unknown> };
type State = { run: { id: string; status: string }; events: { stage: string; decision: string; duration_ms: number }[]; proposals: Proposal[]; register: { row_key: string; value: string; citation: { doc_id: string; span: { start: number; end: number } } }[] };
const API = import.meta.env.VITE_GROUNDLINE_API ?? "http://localhost:8000";
const initial = `Document: Vendor Contract\nVendor: Northstar Forge\nMonthly fee: USD 5,000\nPayment terms: Net 30\n\n--- invoice.txt ---\nDocument: Invoice\nVendor: Northstar Forge\nMonthly fee: USD 5,000\nPayment terms: Net 30`;

function splitSources(text: string) {
  return text.split(/\n---\s*([^\n]+)\s*---\n/g).reduce<{ filename: string; content: string }[]>((all, part, index, source) => {
    if (index === 0) return [{ filename: "contract.txt", content: part }];
    if (index % 2 === 0) all.push({ filename: source[index - 1].trim(), content: part });
    return all;
  }, []);
}

function App() {
  const [sources, setSources] = useState(initial);
  const [state, setState] = useState<State | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const call = async (path: string, options: RequestInit = {}) => { const r = await fetch(`${API}${path}`, { headers: { "Content-Type": "application/json" }, ...options }); if (!r.ok) throw new Error(await r.text()); return r.json(); };
  const refresh = async (id: string) => setState(await call(`/runs/${id}`));
  async function start() { try { setBusy(true); setError(""); const created = await call("/runs", { method: "POST", body: JSON.stringify({ documents: splitSources(sources) }) }); const result = await call(`/runs/${created.run_id}/execute`, { method: "POST" }); setState(result); } catch (e) { setError(e instanceof Error ? e.message : "Could not start run"); } finally { setBusy(false); } }
  async function decide(proposal: Proposal, approved: boolean) { if (!state) return; try { setBusy(true); await call(`/runs/${state.run.id}/approvals`, { method: "POST", body: JSON.stringify({ decisions: [{ proposal_id: proposal.id, approved }] }) }); await refresh(state.run.id); } catch (e) { setError(e instanceof Error ? e.message : "Decision failed"); } finally { setBusy(false); } }
  async function commit() { if (!state) return; try { setBusy(true); setState(await call(`/runs/${state.run.id}/resume`, { method: "POST" })); } catch (e) { setError(e instanceof Error ? e.message : "Commit failed"); } finally { setBusy(false); } }
  const pending = state?.proposals.filter(p => p.decision === "pending") ?? [];
  return <main><header><p>GROUNDLINE / REVIEW DESK</p><h1>Decide before it lands.</h1><span>Each fact holds its evidence. Each decision has a human owner.</span></header><section className="intake"><label>Related source documents. Separate documents with <code>--- filename ---</code>.<textarea value={sources} onChange={e => setSources(e.target.value)} /></label><button onClick={start} disabled={busy}>Run analysis</button>{error && <output>{error}</output>}</section>{state && <><section className="status"><strong>{state.run.status.replaceAll("_", " ")}</strong><div>{state.events.map(event => <span key={`${event.stage}-${event.decision}`}>{event.stage} · {event.decision} · {event.duration_ms}ms</span>)}</div></section><section><h2>Review queue</h2>{state.proposals.map(proposal => <article className={`proposal ${proposal.decision}`} key={proposal.id}><small>{proposal.proposal_type.replaceAll("_", " ")}</small><pre>{JSON.stringify(proposal.payload, null, 2)}</pre>{proposal.decision === "pending" ? <div><button onClick={() => decide(proposal, true)} disabled={busy}>Approve</button><button className="reject" onClick={() => decide(proposal, false)} disabled={busy}>Reject</button></div> : <b>{proposal.decision}</b>}</article>)}{state.run.status === "approved" && <button onClick={commit} disabled={busy}>Commit approved output</button>}{state.run.status === "awaiting_approval" && pending.length === 0 && <button onClick={commit} disabled={busy}>Resume and commit</button>}</section><section><h2>Committed register</h2>{state.register.length ? <table><tbody>{state.register.map(row => <tr key={row.row_key}><td>{row.row_key}</td><td>{row.value}</td><td><code>{row.citation.doc_id}:{row.citation.span.start}-{row.citation.span.end}</code></td></tr>)}</tbody></table> : <p>No committed rows yet.</p>}</section></>}</main>;
}
createRoot(document.getElementById("root")!).render(<App />);
