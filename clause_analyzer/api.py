"""Minimal FastAPI service:  uvicorn clause_analyzer.api:app --reload"""

from __future__ import annotations

import tempfile
from pathlib import Path

from fastapi import FastAPI, HTTPException, UploadFile
from pydantic import BaseModel

from .classifier import HybridClassifier
from .pipeline import analyze_file, analyze_text
from .playbook import load_playbook

app = FastAPI(title="Contract Clause Analyzer", version="1.0.0")
_CLF = None
_PB = load_playbook()


def _clf():
    global _CLF
    if _CLF is None:
        _CLF = HybridClassifier()
    return _CLF


class TextIn(BaseModel):
    name: str = "contract.txt"
    text: str


@app.get("/health")
def health():
    return {"status": "ok", "mode": "offline"}


@app.post("/analyze/text")
def analyze_text_endpoint(body: TextIn):
    if not body.text.strip():
        raise HTTPException(400, "empty text")
    return analyze_text(body.text, body.name, _clf(), _PB)


@app.post("/analyze/file")
async def analyze_file_endpoint(file: UploadFile):
    suffix = Path(file.filename or "").suffix.lower()
    if suffix not in {".txt", ".pdf"}:
        raise HTTPException(400, "only .txt and .pdf are supported")
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / f"upload{suffix}"
        p.write_bytes(await file.read())
        result = analyze_file(p, _clf(), _PB)
    result["contract"] = file.filename
    return result
