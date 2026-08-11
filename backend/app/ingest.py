from __future__ import annotations

import csv
import io
import json
import re
from pathlib import Path

from pypdf import PdfReader


SUPPORTED_EXTENSIONS = {".txt", ".md", ".csv", ".json", ".html", ".htm", ".pdf"}


def extract_upload(filename: str, raw: bytes) -> str:
    extension = Path(filename).suffix.lower()
    if extension not in SUPPORTED_EXTENSIONS:
        raise ValueError(f"Unsupported file type {extension or '(none)'}. Supported: {', '.join(sorted(SUPPORTED_EXTENSIONS))}.")
    if extension == ".pdf":
        reader = PdfReader(io.BytesIO(raw))
        return "\n\n".join(f"[Page {number}]\n{page.extract_text() or ''}" for number, page in enumerate(reader.pages, start=1)).strip()
    text = raw.decode("utf-8", errors="replace")
    if extension in {".html", ".htm"}:
        return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", text)).strip()
    if extension == ".json":
        return json.dumps(json.loads(text), indent=2, ensure_ascii=False)
    if extension == ".csv":
        rows = csv.reader(io.StringIO(text))
        return "\n".join(f"{row[0]}: {','.join(row[1:])}" if len(row) >= 2 else " | ".join(row) for row in rows)
    return text
