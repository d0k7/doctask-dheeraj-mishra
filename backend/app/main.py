from __future__ import annotations

import asyncio
import json
import os
from contextlib import asynccontextmanager
from typing import Any, Literal

from fastapi import FastAPI, Form, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from app.core import Database, RunStore, default_database_path
from app.engine import InjectedFailure, RunEngine
from app.ingest import extract_upload
from app.llm import configured_fact_extractor
from app.watch import WatchService


class SourceDocument(BaseModel):
    filename: str
    content: str = Field(min_length=1)


class RuleDefinition(BaseModel):
    id: str = Field(min_length=1)
    description: str = Field(min_length=1)
    fact_key: str = Field(min_length=1)
    mode: Literal["consistent", "required"] = "consistent"


class RunRequest(BaseModel):
    documents: list[SourceDocument] = Field(min_length=1)
    rules: list[RuleDefinition] = Field(default_factory=list)


class Decision(BaseModel):
    proposal_id: str
    approved: bool


class DecisionRequest(BaseModel):
    decisions: list[Decision] = Field(min_length=1)


def parse_rules_json(raw_rules: str | None) -> list[dict[str, str]]:
    if not raw_rules:
        return []
    try:
        parsed = json.loads(raw_rules)
        if not isinstance(parsed, list):
            raise ValueError("rules_json must be a JSON array.")
        return [RuleDefinition.model_validate(rule).model_dump() for rule in parsed]
    except (json.JSONDecodeError, ValueError) as exc:
        raise HTTPException(422, f"Invalid rules_json: {exc}") from exc


def create_app(database_path: str | None = None) -> FastAPI:
    store = RunStore(Database(database_path or default_database_path()))
    engine = RunEngine(store, configured_fact_extractor())
    watch_service = WatchService(store, engine)

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        app.state.store = store
        app.state.engine = engine
        app.state.watch_service = watch_service
        stop = asyncio.Event()

        async def watch_loop():
            while not stop.is_set():
                try:
                    watch_service.scan_enabled_runs()
                except Exception:
                    pass
                try:
                    await asyncio.wait_for(stop.wait(), timeout=float(os.getenv("GROUNDLINE_WATCH_INTERVAL_SECONDS", "5")))
                except asyncio.TimeoutError:
                    continue

        task = asyncio.create_task(watch_loop())
        try:
            yield
        finally:
            stop.set()
            await task

    app = FastAPI(title="Groundline", version="0.1.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:5173"],
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["Content-Type"],
    )

    @app.get("/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.post("/runs", status_code=201)
    def create_run(payload: RunRequest) -> dict[str, str]:
        return {"run_id": store.create_run({"documents": [d.model_dump() for d in payload.documents]})}

    @app.post("/ingest/files", status_code=201)
    async def ingest_files(files: list[UploadFile], rules_json: str | None = Form(default=None)) -> dict[str, str]:
        documents = []
        for uploaded in files:
            if not uploaded.filename:
                raise HTTPException(422, "Every upload needs a filename.")
            try:
                documents.append({"filename": uploaded.filename, "content": extract_upload(uploaded.filename, await uploaded.read())})
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            except Exception as exc:
                raise HTTPException(422, f"Could not read {uploaded.filename}: {exc}") from exc
        if not documents:
            raise HTTPException(422, "Upload at least one source file.")
        return {"run_id": store.create_run({"documents": documents, "rules": parse_rules_json(rules_json)})}

    @app.post("/runs/{run_id}/execute")
    def execute(run_id: str, failure_after_nodes: int | None = None) -> dict[str, Any]:
        try:
            return engine.execute(run_id, failure_after_nodes)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        except InjectedFailure as exc:
            raise HTTPException(503, str(exc)) from exc

    @app.post("/runs/{run_id}/resume")
    def resume(run_id: str) -> dict[str, Any]:
        try:
            return engine.resume(run_id)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc

    @app.post("/runs/{run_id}/updates")
    def incremental_update(run_id: str, payload: RunRequest) -> dict[str, Any]:
        try:
            return engine.update(run_id, [document.model_dump() for document in payload.documents])
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/runs/{run_id}/updates/files")
    async def incremental_file_update(run_id: str, files: list[UploadFile]) -> dict[str, Any]:
        documents = []
        for uploaded in files:
            if not uploaded.filename:
                raise HTTPException(422, "Every upload needs a filename.")
            try:
                documents.append({"filename": uploaded.filename, "content": extract_upload(uploaded.filename, await uploaded.read())})
            except ValueError as exc:
                raise HTTPException(422, str(exc)) from exc
            except Exception as exc:
                raise HTTPException(422, f"Could not read {uploaded.filename}: {exc}") from exc
        if not documents:
            raise HTTPException(422, "Upload at least one source file.")
        try:
            return engine.update(run_id, documents)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.post("/runs/{run_id}/watch")
    def set_watch(run_id: str, enabled: bool = True) -> dict[str, Any]:
        try:
            store.enable_watch(run_id, enabled)
            return {"run_id": run_id, "watch_enabled": enabled, "directory": str(watch_service.directory)}
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc

    @app.post("/runs/{run_id}/watch/scan")
    def scan_watch(run_id: str) -> dict[str, Any]:
        try:
            return watch_service.scan(run_id)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc

    @app.post("/runs/{run_id}/approvals")
    def approvals(run_id: str, payload: DecisionRequest) -> dict[str, Any]:
        try:
            return engine.decide(run_id, [item.model_dump() for item in payload.decisions])
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc
        except ValueError as exc:
            raise HTTPException(409, str(exc)) from exc

    @app.get("/runs/{run_id}")
    def status(run_id: str) -> dict[str, Any]:
        try:
            return engine.status(run_id)
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc

    @app.get("/runs/{run_id}/search")
    def search(run_id: str, query: str, limit: int = 5) -> dict[str, Any]:
        if not query.strip():
            raise HTTPException(422, "Search query cannot be blank.")
        if not 1 <= limit <= 20:
            raise HTTPException(422, "Search limit must be between 1 and 20.")
        try:
            return {"query": query, "results": store.search_documents(run_id, query, limit)}
        except KeyError as exc:
            raise HTTPException(404, str(exc)) from exc

    return app


app = create_app()
