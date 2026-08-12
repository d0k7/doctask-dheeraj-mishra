from fastapi.testclient import TestClient

from app.main import create_app


def test_source_search_returns_a_cited_relevant_document(tmp_path):
    client = TestClient(create_app(str(tmp_path / "search.db")))
    created = client.post(
        "/runs",
        json={"documents": [
            {"filename": "contract.txt", "content": "Document: Contract\nVendor: Northstar Forge\nMonthly fee: USD 5,000\n"},
            {"filename": "invoice.txt", "content": "Document: Invoice\nVendor: Northstar Forge\nMonthly fee: USD 5,000\n"},
        ]},
    )
    run_id = created.json()["run_id"]
    client.post(f"/runs/{run_id}/execute")
    response = client.get(f"/runs/{run_id}/search", params={"query": "invoice"})
    assert response.status_code == 200
    result = response.json()["results"][0]
    assert result["filename"] == "invoice.txt"
    assert result["citation"]["doc_id"] == result["doc_id"]
    assert result["citation"]["span"]["start"] == 0
