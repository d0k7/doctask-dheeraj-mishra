from fastapi.testclient import TestClient

from app.main import create_app


def test_ingest_files_accepts_csv_and_creates_a_runnable_run(tmp_path):
    client = TestClient(create_app(str(tmp_path / "api.db")))
    response = client.post(
        "/ingest/files",
        files=[("files", ("invoice.csv", b"Document,Invoice\nMonthly fee,USD 5,000\n", "text/csv"))],
    )
    assert response.status_code == 201
    run_id = response.json()["run_id"]
    state = client.post(f"/runs/{run_id}/execute")
    assert state.status_code == 200
    assert state.json()["run"]["status"] == "awaiting_approval"


def test_ingest_files_explains_an_unsupported_upload(tmp_path):
    client = TestClient(create_app(str(tmp_path / "api.db")))
    response = client.post("/ingest/files", files=[("files", ("contract.docx", b"binary", "application/octet-stream"))])
    assert response.status_code == 422
    assert "Unsupported file type" in response.json()["detail"]


def test_incremental_file_upload_uses_the_same_ingestion_contract(tmp_path):
    client = TestClient(create_app(str(tmp_path / "api.db")))
    created = client.post(
        "/runs",
        json={"documents": [{"filename": "contract.txt", "content": "Document: Contract\nVendor: Northstar Forge\nMonthly fee: USD 5,000\n"}]},
    )
    run_id = created.json()["run_id"]
    waiting = client.post(f"/runs/{run_id}/execute").json()
    client.post(f"/runs/{run_id}/approvals", json={"decisions": [{"proposal_id": item["id"], "approved": True} for item in waiting["proposals"]]})
    client.post(f"/runs/{run_id}/resume")
    response = client.post(
        f"/runs/{run_id}/updates/files",
        files=[("files", ("amendment.txt", b"Document: Amendment\nMonthly fee: USD 6,500\n", "text/plain"))],
    )
    assert response.status_code == 200
    assert response.json()["run"]["status"] == "awaiting_approval"
