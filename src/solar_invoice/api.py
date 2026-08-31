from __future__ import annotations

from pathlib import Path
from tempfile import NamedTemporaryFile
from typing import Annotated

import pymupdf as fitz
import pytesseract
from fastapi import FastAPI, File, HTTPException, UploadFile

from solar_invoice.extraction import extract_invoice
from solar_invoice.models import InvoiceRecord

app = FastAPI(title="Synthetic Solar Invoice Extraction API", version="0.1.0")
MAX_UPLOAD_BYTES = 10 * 1024 * 1024


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.post("/extract", response_model=InvoiceRecord)
async def extract(file: Annotated[UploadFile, File(...)]) -> InvoiceRecord:
    if file.content_type != "application/pdf":
        raise HTTPException(status_code=415, detail="Only PDF uploads are accepted")
    content = await file.read(MAX_UPLOAD_BYTES + 1)
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded PDF is empty")
    if len(content) > MAX_UPLOAD_BYTES:
        raise HTTPException(status_code=413, detail="PDF exceeds 10 MB limit")
    source_name = (file.filename or "upload.pdf").replace("\\", "/").rsplit("/", 1)[-1] or "upload.pdf"
    with NamedTemporaryFile(suffix=".pdf") as stream:
        stream.write(content)
        stream.flush()
        try:
            record = extract_invoice(Path(stream.name))
            return record.model_copy(update={"source_file": source_name})
        except (ValueError, RuntimeError, OSError, fitz.FileDataError, pytesseract.TesseractNotFoundError) as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
