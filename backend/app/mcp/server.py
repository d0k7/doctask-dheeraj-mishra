"""MCP mirror of the REST interface. Start with: python -m app.mcp.server"""
from app.core import Database, RunStore, default_database_path
from app.engine import RunEngine
from app.llm import configured_fact_extractor

try:
    from mcp.server import MCPServer
except ImportError as exc:  # pragma: no cover
    raise RuntimeError("Install the project dependencies before starting the MCP server.") from exc


store = RunStore(Database(default_database_path()))
engine = RunEngine(store, configured_fact_extractor())
mcp = MCPServer("groundline", description="Grounded, review-gated document analysis.")


@mcp.tool()
def ingest(documents: list[dict[str, str]]) -> dict:
    """Create a run and ingest a related pile of source documents."""
    run_id = store.create_run({"documents": documents})
    return engine.execute(run_id)


@mcp.tool()
def review(run_id: str) -> dict:
    """Return itemized findings, conflicts and staged register updates for review."""
    return engine.status(run_id)


@mcp.tool()
def approve(run_id: str, decisions: list[dict]) -> dict:
    """Explicitly approve or reject each proposed item, then resume when complete."""
    return engine.decide(run_id, decisions)


@mcp.tool()
def export(run_id: str) -> dict:
    """Commit approved output and return the grounded register."""
    return engine.resume(run_id)


@mcp.tool()
def search_sources(run_id: str, query: str, limit: int = 5) -> dict:
    """Retrieve the most relevant grounded source documents with citations."""
    return {"query": query, "results": store.search_documents(run_id, query, limit)}


if __name__ == "__main__":  # pragma: no cover
    mcp.run()
