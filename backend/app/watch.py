from __future__ import annotations

import hashlib
import os
from pathlib import Path

from app.core import RunStore
from app.engine import RunEngine
from app.ingest import SUPPORTED_EXTENSIONS, extract_upload


class WatchService:
    """Folder watcher with durable duplicate detection from document content hashes."""

    def __init__(self, store: RunStore, engine: RunEngine, directory: str | None = None):
        self.store = store
        self.engine = engine
        self.directory = Path(directory or os.getenv("GROUNDLINE_WATCH_DIR", "data/inbox"))

    def scan(self, run_id: str) -> dict:
        run = self.store.run(run_id)
        if run["status"] != "completed":
            return {"run_id": run_id, "decision": "skip_not_committed", "files": []}
        if not self.directory.exists():
            return {"run_id": run_id, "decision": "skip_missing_directory", "files": []}
        known = self.store.document_hashes(run_id)
        documents = []
        for path in sorted(candidate for candidate in self.directory.rglob("*") if candidate.is_file() and candidate.suffix.lower() in SUPPORTED_EXTENSIONS):
            raw = path.read_bytes()
            content = extract_upload(path.name, raw)
            if hashlib.sha256(content.encode("utf-8")).hexdigest() in known:
                continue
            documents.append({"filename": path.name, "content": content})
        if not documents:
            return {"run_id": run_id, "decision": "skip_no_new_documents", "files": []}
        self.engine.update(run_id, documents)
        return {"run_id": run_id, "decision": "incremental_update_started", "files": [document["filename"] for document in documents]}

    def scan_enabled_runs(self) -> list[dict]:
        return [self.scan(run_id) for run_id in self.store.watched_completed_runs()]
