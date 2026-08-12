from app.core import Database, RunStore
from app.engine import RunEngine
from app.watch import WatchService


def decide_and_commit(engine: RunEngine, run_id: str):
    waiting = engine.execute(run_id)
    engine.decide(run_id, [{"proposal_id": proposal["id"], "approved": True} for proposal in waiting["proposals"]])
    return engine.resume(run_id)


def test_watcher_starts_an_incremental_run_only_for_unseen_files(tmp_path):
    store = RunStore(Database(str(tmp_path / "watch.db")))
    engine = RunEngine(store)
    source = tmp_path / "inbox"
    source.mkdir()
    run_id = store.create_run({"documents": [{"filename": "contract.txt", "content": "Document: Contract\nVendor: Northstar Forge\nMonthly fee: USD 5,000\n"}]})
    assert decide_and_commit(engine, run_id)["run"]["status"] == "completed"
    (source / "amendment.txt").write_text("Document: Amendment\nMonthly fee: USD 6,500\n", encoding="utf-8")
    watcher = WatchService(store, engine, str(source))
    first = watcher.scan(run_id)
    assert first["decision"] == "incremental_update_started"
    assert first["files"] == ["amendment.txt"]
    assert engine.status(run_id)["run"]["status"] == "awaiting_approval"
    assert watcher.scan(run_id)["decision"] == "skip_not_committed"
