import pytest

from app.ingest import extract_upload


def test_extracts_html_without_markup():
    assert extract_upload("contract.html", b"<h1>Vendor Contract</h1><p>Monthly fee: USD 5,000</p>") == "Vendor Contract Monthly fee: USD 5,000"


def test_normalizes_csv_for_the_fact_extractor():
    assert extract_upload("invoice.csv", b"Monthly fee,USD 5,000\n") == "Monthly fee: USD 5,000"


def test_rejects_unannounced_binary_formats():
    with pytest.raises(ValueError, match="Unsupported"):
        extract_upload("contract.docx", b"not a docx")
