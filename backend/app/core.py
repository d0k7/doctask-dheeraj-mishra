from __future__ import annotations

import hashlib
import json
import math
import os
import re
import sqlite3
import time
import uuid
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterator

import psycopg
from psycopg.rows import dict_row


STAGES = (
    "ingest",
    "classify",
    "extract",
    "conflict_check",
    "synthesize",
    "rules_check",
    "findings",
    "human_gate",
    "commit",
)
VECTOR_DIMENSIONS = 1536


def stable_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def digest(value: Any) -> str:
    return hashlib.sha256(stable_json(value).encode("utf-8")).hexdigest()


def deterministic_embedding(text: str) -> list[float]:
    """Offline-safe hashing embedding used until a configured semantic provider is available."""
    vector = [0.0] * VECTOR_DIMENSIONS
    for token in re.findall(r"[\w'-]+", text.lower()):
        token_hash = hashlib.sha256(token.encode("utf-8")).digest()
        index = int.from_bytes(token_hash[:4], "big") % VECTOR_DIMENSIONS
        vector[index] += 1.0 if token_hash[4] % 2 else -1.0
    magnitude = math.sqrt(sum(value * value for value in vector))
    return [value / magnitude for value in vector] if magnitude else vector


def vector_literal(vector: list[float]) -> str:
    return "[" + ",".join(f"{value:.8f}" for value in vector) + "]"


def cosine_similarity(left: list[float], right: list[float]) -> float:
    return sum(a * b for a, b in zip(left, right, strict=True))


@dataclass(frozen=True)
class Database:
    path: str

    @property
    def is_postgres(self) -> bool:
        return self.path.startswith(("postgres://", "postgresql://"))

    @contextmanager
    def connection(self) -> Iterator[Any]:
        if self.is_postgres:
            connection = _PostgresCompatibilityConnection(psycopg.connect(self.path, row_factory=dict_row))
        else:
            Path(self.path).parent.mkdir(parents=True, exist_ok=True)
            connection = sqlite3.connect(self.path, timeout=15, isolation_level=None)
            connection.row_factory = sqlite3.Row
        try:
            yield connection
            if self.is_postgres:
                connection.commit()
        except Exception:
            if self.is_postgres:
                connection.rollback()
            raise
        finally:
            connection.close()

    def initialize(self) -> None:
        with self.connection() as conn:
            if self.is_postgres:
                conn.executescript(POSTGRES_SCHEMA)
            else:
                conn.executescript(SQLITE_SCHEMA)
                run_columns = {row[1] for row in conn.execute("PRAGMA table_info(runs)").fetchall()}
                document_columns = {row[1] for row in conn.execute("PRAGMA table_info(documents)").fetchall()}
                if "update_batch" not in run_columns:
                    conn.execute("ALTER TABLE runs ADD COLUMN update_batch INTEGER NOT NULL DEFAULT 0")
                if "watch_enabled" not in run_columns:
                    conn.execute("ALTER TABLE runs ADD COLUMN watch_enabled INTEGER NOT NULL DEFAULT 0")
                if "update_batch" not in document_columns:
                    conn.execute("ALTER TABLE documents ADD COLUMN update_batch INTEGER NOT NULL DEFAULT 0")
                if "embedding_json" not in document_columns:
                    conn.execute("ALTER TABLE documents ADD COLUMN embedding_json TEXT")


class _PostgresCompatibilityConnection:
    """Small compatibility layer so the same durable-store code runs in tests and Postgres."""

    def __init__(self, connection: psycopg.Connection):
        self._connection = connection

    def execute(self, query: str, parameters: tuple[Any, ...] = ()):
        query = query.replace("INSERT OR IGNORE INTO", "INSERT INTO")
        if "INSERT INTO facts" in query and "ON CONFLICT" not in query:
            query += " ON CONFLICT (run_id, doc_id, fact_key, span_start) DO NOTHING"
        return self._connection.execute(query.replace("?", "%s"), parameters)

    def executescript(self, script: str) -> None:
        for statement in script.split(";"):
            if statement.strip():
                self._connection.execute(statement)

    def commit(self) -> None:
        self._connection.commit()

    def rollback(self) -> None:
        self._connection.rollback()

    def close(self) -> None:
        self._connection.close()


SQLITE_SCHEMA = """
                PRAGMA journal_mode=WAL;
                PRAGMA foreign_keys=ON;
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    next_stage INTEGER NOT NULL DEFAULT 0,
                    inputs_json TEXT NOT NULL,
                    update_batch INTEGER NOT NULL DEFAULT 0,
                    watch_enabled INTEGER NOT NULL DEFAULT 0,
                    version INTEGER NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL,
                    updated_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES runs(id),
                    filename TEXT NOT NULL,
                    content TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    document_type TEXT,
                    update_batch INTEGER NOT NULL DEFAULT 0,
                    embedding_json TEXT,
                    created_at REAL NOT NULL
                );
                CREATE TABLE IF NOT EXISTS facts (
                    id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES runs(id),
                    doc_id TEXT NOT NULL REFERENCES documents(id),
                    fact_key TEXT NOT NULL,
                    fact_value TEXT NOT NULL,
                    span_start INTEGER NOT NULL,
                    span_end INTEGER NOT NULL,
                    citation_json TEXT NOT NULL,
                    UNIQUE(run_id, doc_id, fact_key, span_start)
                );
                CREATE TABLE IF NOT EXISTS proposals (
                    id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES runs(id),
                    proposal_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    decision TEXT NOT NULL DEFAULT 'pending',
                    decided_at REAL,
                    version INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS register_rows (
                    id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES runs(id),
                    row_key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    citation_json TEXT NOT NULL,
                    row_hash TEXT NOT NULL,
                    version INTEGER NOT NULL DEFAULT 0,
                    UNIQUE(run_id, row_key)
                );
                CREATE TABLE IF NOT EXISTS run_events (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    run_id TEXT NOT NULL REFERENCES runs(id),
                    stage TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    detail_json TEXT NOT NULL,
                    duration_ms INTEGER NOT NULL,
                    cost_usd REAL NOT NULL DEFAULT 0,
                    created_at REAL NOT NULL
                );
"""

POSTGRES_SCHEMA = """
                CREATE EXTENSION IF NOT EXISTS vector;
                CREATE TABLE IF NOT EXISTS runs (
                    id TEXT PRIMARY KEY,
                    status TEXT NOT NULL,
                    next_stage INTEGER NOT NULL DEFAULT 0,
                    inputs_json TEXT NOT NULL,
                    update_batch INTEGER NOT NULL DEFAULT 0,
                    watch_enabled INTEGER NOT NULL DEFAULT 0,
                    version INTEGER NOT NULL DEFAULT 0,
                    created_at DOUBLE PRECISION NOT NULL,
                    updated_at DOUBLE PRECISION NOT NULL
                );
                CREATE TABLE IF NOT EXISTS documents (
                    id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES runs(id),
                    filename TEXT NOT NULL,
                    content TEXT NOT NULL,
                    content_hash TEXT NOT NULL,
                    document_type TEXT,
                    update_batch INTEGER NOT NULL DEFAULT 0,
                    embedding vector(1536),
                    embedding_json TEXT,
                    created_at DOUBLE PRECISION NOT NULL
                );
                CREATE TABLE IF NOT EXISTS facts (
                    id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES runs(id),
                    doc_id TEXT NOT NULL REFERENCES documents(id),
                    fact_key TEXT NOT NULL,
                    fact_value TEXT NOT NULL,
                    span_start INTEGER NOT NULL,
                    span_end INTEGER NOT NULL,
                    citation_json TEXT NOT NULL,
                    UNIQUE(run_id, doc_id, fact_key, span_start)
                );
                CREATE TABLE IF NOT EXISTS proposals (
                    id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES runs(id),
                    proposal_type TEXT NOT NULL,
                    payload_json TEXT NOT NULL,
                    decision TEXT NOT NULL DEFAULT 'pending',
                    decided_at DOUBLE PRECISION,
                    version INTEGER NOT NULL DEFAULT 0
                );
                CREATE TABLE IF NOT EXISTS register_rows (
                    id TEXT PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES runs(id),
                    row_key TEXT NOT NULL,
                    value TEXT NOT NULL,
                    citation_json TEXT NOT NULL,
                    row_hash TEXT NOT NULL,
                    version INTEGER NOT NULL DEFAULT 0,
                    UNIQUE(run_id, row_key)
                );
                CREATE TABLE IF NOT EXISTS run_events (
                    id BIGSERIAL PRIMARY KEY,
                    run_id TEXT NOT NULL REFERENCES runs(id),
                    stage TEXT NOT NULL,
                    decision TEXT NOT NULL,
                    detail_json TEXT NOT NULL,
                    duration_ms INTEGER NOT NULL,
                    cost_usd DOUBLE PRECISION NOT NULL DEFAULT 0,
                    created_at DOUBLE PRECISION NOT NULL
                );
                ALTER TABLE runs ADD COLUMN IF NOT EXISTS update_batch INTEGER NOT NULL DEFAULT 0;
                ALTER TABLE runs ADD COLUMN IF NOT EXISTS watch_enabled INTEGER NOT NULL DEFAULT 0;
                ALTER TABLE documents ADD COLUMN IF NOT EXISTS update_batch INTEGER NOT NULL DEFAULT 0;
                ALTER TABLE documents ADD COLUMN IF NOT EXISTS embedding_json TEXT;
"""


class RunStore:
    """Durable run ledger. SQLite powers tests; the SQL is portable to Postgres."""

    def __init__(self, database: Database):
        self.database = database
        self.database.initialize()

    def create_run(self, inputs: dict[str, Any]) -> str:
        run_id = str(uuid.uuid4())
        now = time.time()
        with self.database.connection() as conn:
            conn.execute(
                "INSERT INTO runs(id,status,inputs_json,created_at,updated_at) VALUES(?,?,?,?,?)",
                (run_id, "created", stable_json(inputs), now, now),
            )
        return run_id

    def run(self, run_id: str) -> dict[str, Any]:
        with self.database.connection() as conn:
            row = conn.execute("SELECT * FROM runs WHERE id=?", (run_id,)).fetchone()
        if not row:
            raise KeyError(f"Unknown run_id {run_id}")
        result = dict(row)
        result["inputs"] = json.loads(result.pop("inputs_json"))
        return result

    def update_run(self, run_id: str, *, status: str | None = None, next_stage: int | None = None) -> None:
        current = self.run(run_id)
        values = {
            "status": status if status is not None else current["status"],
            "next_stage": next_stage if next_stage is not None else current["next_stage"],
        }
        with self.database.connection() as conn:
            cursor = conn.execute(
                "UPDATE runs SET status=?, next_stage=?, version=version+1, updated_at=? WHERE id=? AND version=?",
                (values["status"], values["next_stage"], time.time(), run_id, current["version"]),
            )
        if cursor.rowcount != 1:
            raise RuntimeError("Concurrent run update detected. Retry the operation.")

    def event(self, run_id: str, stage: str, decision: str, detail: dict[str, Any], started: float, cost_usd: float = 0.0) -> None:
        with self.database.connection() as conn:
            conn.execute(
                "INSERT INTO run_events(run_id,stage,decision,detail_json,duration_ms,cost_usd,created_at) VALUES(?,?,?,?,?,?,?)",
                (run_id, stage, decision, stable_json(detail), int((time.perf_counter() - started) * 1000), cost_usd, time.time()),
            )

    def events(self, run_id: str) -> list[dict[str, Any]]:
        with self.database.connection() as conn:
            rows = conn.execute("SELECT * FROM run_events WHERE run_id=? ORDER BY id", (run_id,)).fetchall()
        return [{**dict(row), "detail": json.loads(row["detail_json"])} for row in rows]

    def has_documents(self, run_id: str) -> bool:
        with self.database.connection() as conn:
            return bool(conn.execute("SELECT 1 FROM documents WHERE run_id=? LIMIT 1", (run_id,)).fetchone())

    def add_document(self, run_id: str, item: dict[str, str], update_batch: int = 0) -> str:
        content = item["content"]
        document_id = str(uuid.uuid4())
        with self.database.connection() as conn:
            conn.execute(
                "INSERT INTO documents(id,run_id,filename,content,content_hash,update_batch,created_at) VALUES(?,?,?,?,?,?,?)",
                (document_id, run_id, item["filename"], content, hashlib.sha256(content.encode()).hexdigest(), update_batch, time.time()),
            )
        self.set_embedding(document_id, deterministic_embedding(content))
        return document_id

    def set_embedding(self, document_id: str, embedding: list[float]) -> None:
        serialized = stable_json(embedding)
        with self.database.connection() as conn:
            if self.database.is_postgres:
                conn.execute(
                    "UPDATE documents SET embedding=?::vector, embedding_json=? WHERE id=?",
                    (vector_literal(embedding), serialized, document_id),
                )
            else:
                conn.execute("UPDATE documents SET embedding_json=? WHERE id=?", (serialized, document_id))

    def documents(self, run_id: str, update_batch: int | None = None) -> list[dict[str, Any]]:
        with self.database.connection() as conn:
            if update_batch is None:
                rows = conn.execute("SELECT * FROM documents WHERE run_id=? ORDER BY filename", (run_id,)).fetchall()
            else:
                rows = conn.execute("SELECT * FROM documents WHERE run_id=? AND update_batch=? ORDER BY filename", (run_id, update_batch)).fetchall()
        return [dict(row) for row in rows]

    def begin_incremental_update(self, run_id: str, documents: list[dict[str, str]]) -> int:
        current = self.run(run_id)
        if current["status"] != "completed":
            raise ValueError("Incremental updates require a completed, committed run.")
        batch = current["update_batch"] + 1
        for document in documents:
            self.add_document(run_id, document, update_batch=batch)
        with self.database.connection() as conn:
            cursor = conn.execute(
                "UPDATE runs SET status='running', next_stage=1, update_batch=?, version=version+1, updated_at=? WHERE id=? AND version=?",
                (batch, time.time(), run_id, current["version"]),
            )
        if cursor.rowcount != 1:
            raise RuntimeError("Concurrent run update detected. Retry the operation.")
        return batch

    def set_type(self, doc_id: str, document_type: str) -> None:
        with self.database.connection() as conn:
            conn.execute("UPDATE documents SET document_type=? WHERE id=?", (document_type, doc_id))

    def add_fact(self, run_id: str, doc_id: str, key: str, value: str, start: int, end: int) -> None:
        citation = {"doc_id": doc_id, "span": {"start": start, "end": end}}
        with self.database.connection() as conn:
            conn.execute(
                "INSERT OR IGNORE INTO facts(id,run_id,doc_id,fact_key,fact_value,span_start,span_end,citation_json) VALUES(?,?,?,?,?,?,?,?)",
                (str(uuid.uuid4()), run_id, doc_id, key, value, start, end, stable_json(citation)),
            )

    def facts(self, run_id: str) -> list[dict[str, Any]]:
        with self.database.connection() as conn:
            rows = conn.execute("SELECT * FROM facts WHERE run_id=? ORDER BY fact_key,doc_id", (run_id,)).fetchall()
        return [{**dict(row), "citation": json.loads(row["citation_json"])} for row in rows]

    def touched_fact_keys(self, run_id: str, update_batch: int) -> set[str]:
        with self.database.connection() as conn:
            rows = conn.execute(
                "SELECT DISTINCT facts.fact_key FROM facts JOIN documents ON facts.doc_id=documents.id WHERE facts.run_id=? AND documents.update_batch=?",
                (run_id, update_batch),
            ).fetchall()
        return {row["fact_key"] for row in rows}

    def enable_watch(self, run_id: str, enabled: bool) -> None:
        current = self.run(run_id)
        with self.database.connection() as conn:
            cursor = conn.execute(
                "UPDATE runs SET watch_enabled=?, version=version+1, updated_at=? WHERE id=? AND version=?",
                (int(enabled), time.time(), run_id, current["version"]),
            )
        if cursor.rowcount != 1:
            raise RuntimeError("Concurrent run update detected. Retry the operation.")

    def watched_completed_runs(self) -> list[str]:
        with self.database.connection() as conn:
            rows = conn.execute("SELECT id FROM runs WHERE watch_enabled=1 AND status='completed'").fetchall()
        return [row["id"] for row in rows]

    def document_hashes(self, run_id: str) -> set[str]:
        with self.database.connection() as conn:
            rows = conn.execute("SELECT content_hash FROM documents WHERE run_id=?", (run_id,)).fetchall()
        return {row["content_hash"] for row in rows}

    def search_documents(self, run_id: str, query: str, limit: int = 5) -> list[dict[str, Any]]:
        query_embedding = deterministic_embedding(query)
        with self.database.connection() as conn:
            if self.database.is_postgres:
                rows = conn.execute(
                    "SELECT id,filename,content,1-(embedding <=> ?::vector) AS score FROM documents "
                    "WHERE run_id=? AND embedding IS NOT NULL ORDER BY embedding <=> ?::vector LIMIT ?",
                    (vector_literal(query_embedding), run_id, vector_literal(query_embedding), limit),
                ).fetchall()
                return [
                    {"doc_id": row["id"], "filename": row["filename"], "score": float(row["score"]), "content": row["content"], "citation": {"doc_id": row["id"], "span": {"start": 0, "end": len(row["content"])}}}
                    for row in rows
                ]
            rows = conn.execute("SELECT id,filename,content,embedding_json FROM documents WHERE run_id=?", (run_id,)).fetchall()
        results = [
            {"doc_id": row["id"], "filename": row["filename"], "score": cosine_similarity(query_embedding, json.loads(row["embedding_json"])), "content": row["content"], "citation": {"doc_id": row["id"], "span": {"start": 0, "end": len(row["content"])}}}
            for row in rows
            if row["embedding_json"]
        ]
        return sorted(results, key=lambda item: item["score"], reverse=True)[:limit]

    def add_proposal(self, run_id: str, proposal_type: str, payload: dict[str, Any]) -> str:
        proposal_id = str(uuid.uuid4())
        payload_json = stable_json(payload)
        with self.database.connection() as conn:
            existing = conn.execute(
                "SELECT id FROM proposals WHERE run_id=? AND proposal_type=? AND payload_json=? LIMIT 1",
                (run_id, proposal_type, payload_json),
            ).fetchone()
            if existing:
                return existing["id"]
            conn.execute(
                "INSERT INTO proposals(id,run_id,proposal_type,payload_json) VALUES(?,?,?,?)",
                (proposal_id, run_id, proposal_type, payload_json),
            )
        return proposal_id

    def proposals(self, run_id: str) -> list[dict[str, Any]]:
        with self.database.connection() as conn:
            rows = conn.execute("SELECT * FROM proposals WHERE run_id=? ORDER BY proposal_type,id", (run_id,)).fetchall()
        return [{**dict(row), "payload": json.loads(row["payload_json"])} for row in rows]

    def decide(self, run_id: str, proposal_id: str, approved: bool) -> None:
        with self.database.connection() as conn:
            cursor = conn.execute(
                "UPDATE proposals SET decision=?, decided_at=?, version=version+1 WHERE id=? AND run_id=? AND decision='pending'",
                ("approved" if approved else "rejected", time.time(), proposal_id, run_id),
            )
        if cursor.rowcount != 1:
            raise ValueError("Proposal is missing or already decided.")

    def commit(self, run_id: str) -> int:
        rows = self.proposals(run_id)
        if any(row["decision"] == "pending" for row in rows):
            raise ValueError("Every proposal needs an explicit approval or rejection before commit.")
        applied = 0
        with self.database.connection() as conn:
            for proposal in rows:
                if proposal["decision"] != "approved" or proposal["proposal_type"] != "register_update":
                    continue
                payload = proposal["payload"]
                row_hash = digest(payload)
                conn.execute(
                    "INSERT INTO register_rows(id,run_id,row_key,value,citation_json,row_hash) VALUES(?,?,?,?,?,?) "
                    "ON CONFLICT(run_id,row_key) DO UPDATE SET value=excluded.value,citation_json=excluded.citation_json,row_hash=excluded.row_hash,version=register_rows.version+1",
                    (str(uuid.uuid4()), run_id, payload["key"], payload["value"], stable_json(payload["citation"]), row_hash),
                )
                applied += 1
        return applied

    def register(self, run_id: str) -> list[dict[str, Any]]:
        with self.database.connection() as conn:
            rows = conn.execute("SELECT * FROM register_rows WHERE run_id=? ORDER BY row_key", (run_id,)).fetchall()
        return [{**dict(row), "citation": json.loads(row["citation_json"])} for row in rows]


def default_database_path() -> str:
    return os.getenv("DATABASE_URL") or os.getenv("GROUNDLINE_DB", str(Path(".groundline") / "groundline.db"))
