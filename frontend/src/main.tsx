import { ChangeEvent, useMemo, useState } from "react";
import { createRoot } from "react-dom/client";
import "./styles.css";

type Citation = { doc_id: string; span: { start: number; end: number } };
type Proposal = { id: string; proposal_type: string; decision: string; payload: Record<string, unknown> };
type SearchResult = { doc_id: string; filename: string; score: number; content: string; citation: Citation };
type RunState = {
  run: { id: string; status: string; update_batch?: number };
  events: { stage: string; decision: string; duration_ms: number }[];
  proposals: Proposal[];
  register: { row_key: string; value: string; citation: Citation; row_hash: string }[];
};

const API = import.meta.env.VITE_GROUNDLINE_API ?? "http://localhost:8000";
const initial = `Document: Vendor Contract
Vendor: Northstar Forge
Monthly fee: USD 5,000
Payment terms: Net 30

--- invoice.txt ---
Document: Invoice
Vendor: Northstar Forge
Monthly fee: USD 5,000
Payment terms: Net 30`;

const initialRules = JSON.stringify([
  {
    id: "monthly-fee-consistency",
    description: "The invoice amount must reflect the current agreed monthly fee.",
    fact_key: "monthly_fee",
    mode: "consistent",
  },
], null, 2);

function splitSources(text: string) {
  return text.split(/\n---\s*([^\n]+)\s*---\n/g).reduce<{ filename: string; content: string }[]>((all, part, index, source) => {
    if (index === 0) return [{ filename: "contract.txt", content: part }];
    if (index % 2 === 0) all.push({ filename: source[index - 1].trim(), content: part });
    return all;
  }, []);
}

const pretty = (value: string) => value.replaceAll("_", " ");
const citationText = (citation: Citation) => `${citation.doc_id}:${citation.span.start}-${citation.span.end}`;

function App() {
  const [sources, setSources] = useState(initial);
  const [rules, setRules] = useState(initialRules);
  const [state, setState] = useState<RunState | null>(null);
  const [files, setFiles] = useState<File[]>([]);
  const [updateFiles, setUpdateFiles] = useState<File[]>([]);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<SearchResult[]>([]);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("Paste sources or upload files to begin.");
  const pending = useMemo(() => state?.proposals.filter(item => item.decision === "pending") ?? [], [state]);
  const call = async (path: string, options: RequestInit = {}) => {
    const response = await fetch(`${API}${path}`, { headers: { "Content-Type": "application/json" }, ...options });
    if (!response.ok) throw new Error(await response.text());
    return response.json();
  };
  const parsedRules = () => {
    try {
      const value: unknown = JSON.parse(rules);
      if (!Array.isArray(value)) throw new Error("Rules must be a JSON array.");
      return value;
    } catch (reason) {
      throw new Error(reason instanceof Error ? `Rules are invalid: ${reason.message}` : "Rules are invalid JSON.");
    }
  };
  const refresh = async (id: string) => setState(await call(`/runs/${id}`));
  const run = async (runId: string) => setState(await call(`/runs/${runId}/execute`, { method: "POST" }));

  async function startFromText() {
    try {
      setBusy(true); setError(""); setResults([]);
      const created = await call("/runs", { method: "POST", body: JSON.stringify({ documents: splitSources(sources), rules: parsedRules() }) });
      await run(created.run_id);
      setNotice("Analysis complete. Review every proposed item before it can commit.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not start run."); }
    finally { setBusy(false); }
  }

  async function startFromFiles(selected: File[]) {
    if (!selected.length) return;
    try {
      setBusy(true); setError(""); setResults([]);
      const form = new FormData(); selected.forEach(file => form.append("files", file));
      form.append("rules_json", JSON.stringify(parsedRules()));
      const response = await fetch(`${API}/ingest/files`, { method: "POST", body: form });
      if (!response.ok) throw new Error(await response.text());
      const created = await response.json();
      await run(created.run_id);
      setNotice(`${selected.length} uploaded source file(s) analyzed. Review the resulting items below.`);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Could not upload files."); }
    finally { setBusy(false); }
  }

  async function decide(proposal: Proposal, approved: boolean) {
    if (!state) return;
    try {
      setBusy(true); setError("");
      await call(`/runs/${state.run.id}/approvals`, { method: "POST", body: JSON.stringify({ decisions: [{ proposal_id: proposal.id, approved }] }) });
      await refresh(state.run.id);
      setNotice(`${approved ? "Approved" : "Rejected"} ${pretty(proposal.proposal_type)}.`);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Decision failed."); }
    finally { setBusy(false); }
  }

  async function commit() {
    if (!state) return;
    try {
      setBusy(true); setError("");
      setState(await call(`/runs/${state.run.id}/resume`, { method: "POST" }));
      setNotice("Approved register updates are now committed.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Commit failed."); }
    finally { setBusy(false); }
  }

  async function search() {
    if (!state || !query.trim()) return;
    try {
      setBusy(true); setError("");
      const payload = await call(`/runs/${state.run.id}/search?query=${encodeURIComponent(query)}&limit=5`);
      setResults(payload.results);
      setNotice(`${payload.results.length} cited source result(s) found.`);
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Search failed."); }
    finally { setBusy(false); }
  }

  async function applyUpdate() {
    if (!state || !updateFiles.length) return;
    try {
      setBusy(true); setError("");
      const form = new FormData(); updateFiles.forEach(file => form.append("files", file));
      const response = await fetch(`${API}/runs/${state.run.id}/updates/files`, { method: "POST", body: form });
      if (!response.ok) throw new Error(await response.text());
      setState(await response.json());
      setUpdateFiles([]); setResults([]);
      setNotice("Focused update completed. Only affected keys were reconsidered; review new items before committing.");
    } catch (reason) { setError(reason instanceof Error ? reason.message : "Incremental update failed."); }
    finally { setBusy(false); }
  }

  const chooseSources = (event: ChangeEvent<HTMLInputElement>) => { const next = Array.from(event.target.files ?? []); setFiles(next); void startFromFiles(next); };
  const chooseUpdate = (event: ChangeEvent<HTMLInputElement>) => setUpdateFiles(Array.from(event.target.files ?? []));

  return <main>
    <header><p className="eyebrow">Groundline / review desk</p><h1>Decide before it lands.</h1><span>Every claim carries a source. Every change has a human owner.</span></header>
    <section className="intake">
      <div><p className="eyebrow">New analysis</p><h2>Bring a related document pile</h2><label className="upload">Upload TXT, MD, HTML, JSON, CSV or PDF<input type="file" multiple accept=".txt,.md,.html,.htm,.json,.csv,.pdf" onChange={chooseSources} /></label></div>
      <label>Or paste labelled source documents. Separate files with <code>--- filename ---</code>.<textarea value={sources} onChange={event => setSources(event.target.value)} /></label>
      <label>Rules to check (JSON). Supported modes: <code>consistent</code> and <code>required</code>.<textarea value={rules} onChange={event => setRules(event.target.value)} /></label>
      <button onClick={startFromText} disabled={busy}>Run pasted analysis</button>
      <p className="notice">{notice}</p>{error && <output>{error}</output>}
    </section>
    {state && <>
      <section className="status"><div><p className="eyebrow">Run state</p><strong>{pretty(state.run.status)}</strong><code>{state.run.id}</code></div><div className="events">{state.events.map((event, index) => <span key={`${event.stage}-${event.decision}-${index}`}>{event.stage} <i>·</i> {event.decision} <i>·</i> {event.duration_ms}ms</span>)}</div></section>
      <section className="review"><div className="section-head"><div><p className="eyebrow">Human gate</p><h2>Review queue</h2></div><b>{pending.length} pending</b></div>{state.proposals.map(proposal => <article className={`proposal ${proposal.decision}`} key={proposal.id}><small>{pretty(proposal.proposal_type)}</small><pre>{JSON.stringify(proposal.payload, null, 2)}</pre>{proposal.decision === "pending" ? <div><button onClick={() => decide(proposal, true)} disabled={busy}>Approve</button><button className="reject" onClick={() => decide(proposal, false)} disabled={busy}>Reject</button></div> : <b className="decision">{proposal.decision}</b>}</article>)}{state.run.status === "approved" && <button onClick={commit} disabled={busy}>Commit approved output</button>}</section>
      <section className="workspace"><div><p className="eyebrow">Grounded retrieval</p><h2>Search source pile</h2><div className="search"><input value={query} onChange={event => setQuery(event.target.value)} onKeyDown={event => event.key === "Enter" && void search()} placeholder="Search sources, for example invoice reference" /><button onClick={search} disabled={busy || !query.trim()}>Search</button></div>{results.map(result => <article className="result" key={result.doc_id}><div><b>{result.filename}</b><small>score {result.score.toFixed(3)} · <code>{citationText(result.citation)}</code></small></div><p>{result.content.slice(0, 420)}{result.content.length > 420 ? "…" : ""}</p></article>)}</div>
      <div><p className="eyebrow">Committed output</p><h2>Register</h2>{state.register.length ? <table><tbody>{state.register.map(row => <tr key={row.row_key}><td>{row.row_key}</td><td>{row.value}</td><td><code>{citationText(row.citation)}</code></td></tr>)}</tbody></table> : <p>No rows have been committed yet.</p>}</div></section>
      {state.run.status === "completed" && <section className="update"><p className="eyebrow">Focused update</p><h2>Add a new related document</h2><p>Only keys touched by this source will be reconsidered. Contradictions stop for review.</p><label className="upload">Select update source<input type="file" multiple accept=".txt,.md,.html,.htm,.json,.csv,.pdf" onChange={chooseUpdate} /></label>{updateFiles.length > 0 && <><small>{updateFiles.map(file => file.name).join(", ")}</small><button onClick={applyUpdate} disabled={busy}>Run focused update</button></>}</section>}
    </>}
  </main>;
}

createRoot(document.getElementById("root")!).render(<App />);
