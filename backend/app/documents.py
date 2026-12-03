import csv
import hashlib
import io
import os
import re
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile

import faiss
import numpy as np
from sqlalchemy import select

from .db import Chunk, Document
from .portfolio import MAX_TEXT_UPLOAD
from .production import portfolio

STORAGE = Path(os.getenv("DOCUMENT_DIR", "runtime/documents"))
MAX_UPLOAD = 8 * 1024 * 1024
MAX_TEXT = 400_000
MIME = {
    ".txt": {"text/plain"},
    ".csv": {"text/csv", "application/vnd.ms-excel", "text/plain"},
    ".pdf": {"application/pdf"},
    ".docx": {"application/vnd.openxmlformats-officedocument.wordprocessingml.document"},
}


def validate_upload(name, mime, body):
    suffix = Path(name).suffix.lower()
    if suffix not in MIME or (mime and mime != "application/octet-stream" and mime not in MIME[suffix]):
        raise ValueError("Upload a PDF, DOCX, TXT, or CSV document")
    if not body or len(body) > MAX_UPLOAD:
        raise ValueError("File must contain data and be at most 8 MiB")
    if suffix == ".pdf" and not body.startswith(b"%PDF-"):
        raise ValueError("Invalid PDF signature")
    if suffix == ".docx" and not body.startswith(b"PK\x03\x04"):
        raise ValueError("Invalid DOCX signature")
    if portfolio():
        validate_portfolio_text(suffix, body)
    return suffix


def validate_portfolio_text(suffix, body):
    if suffix not in {".txt", ".csv"}:
        raise ValueError(
            "Portfolio mode accepts only UTF-8 TXT and CSV. PDF and DOCX require scanned production mode."
        )
    if len(body) > MAX_TEXT_UPLOAD:
        raise ValueError("Portfolio documents must be at most 16 KiB")
    try:
        text = body.decode("utf-8-sig")
    except UnicodeError as exc:
        raise ValueError("Portfolio documents must use UTF-8") from exc
    if (
        not text.strip()
        or any(not (character.isprintable() or character in "\t\r\n") for character in text)
        or re.match(r"\s*(?:%PDF-|#!|<\?xml|<!doctype|<html\b|<script\b)", text, re.I)
    ):
        raise ValueError("Portfolio documents must contain inert, printable text")
    if suffix == ".csv":
        try:
            for index, row in enumerate(csv.reader(io.StringIO(text), strict=True)):
                if index >= 500 or len(row) > 32:
                    raise ValueError("Portfolio CSV files support up to 500 rows and 32 columns")
        except csv.Error as exc:
            raise ValueError("The uploaded CSV is malformed") from exc


def extract(body, suffix):
    if suffix == ".pdf":
        import pymupdf

        with pymupdf.open(stream=body, filetype="pdf") as source:
            if source.needs_pass or len(source) > 200:
                raise ValueError("PDF is encrypted or exceeds the 200-page limit")
            for number, page in enumerate(source, 1):
                blocks = page.get_text(
                    "blocks", sort=True, flags=pymupdf.TEXTFLAGS_TEXT | pymupdf.TEXT_DEHYPHENATE
                )
                yield number, "\n\n".join(block[4] for block in blocks if block[6] == 0), None
    elif suffix == ".docx":
        from docx import Document as WordDocument
        from docx.table import Table

        with ZipFile(io.BytesIO(body)) as source:
            entries = source.infolist()
            if (
                len(entries) > 1024
                or sum(entry.file_size for entry in entries) > 24 * 1024 * 1024
                or "word/document.xml" not in source.namelist()
            ):
                raise ValueError("Invalid or oversized DOCX archive")
        document = WordDocument(io.BytesIO(body))
        section = None
        paragraphs = []
        for item in document.iter_inner_content():
            if isinstance(item, Table):
                paragraphs.extend(" | ".join(cell.text for cell in row.cells) for row in item.rows)
            else:
                if item.style and item.style.name.startswith("Heading"):
                    if paragraphs:
                        yield 1, "\n\n".join(paragraphs), section
                    section, paragraphs = item.text.strip()[:180] or None, []
                paragraphs.append(item.text)
        if paragraphs:
            yield 1, "\n\n".join(paragraphs), section
    else:
        text = body.decode("utf-8-sig")
        if "\x00" in text:
            raise ValueError("Text files must be UTF-8")
        if suffix == ".csv":
            text = "\n".join(" | ".join(row) for row in csv.reader(io.StringIO(text)))
        yield 1, text, "CSV rows" if suffix == ".csv" else None


CHUNK_TARGET = 850
STOP_WORDS = set(
    "a an and are as at be by can did do does for from how i in is it of on or our that the their this to was were what when where which who will with would you please identify find list show".split()
)


def terms(text):
    return set(re.findall(r"[^\W_]{2,}", text.casefold())) - STOP_WORDS


def sentences(text):
    normalized = " ".join(text.split())
    # Keep common abbreviations with their sentence, and keep paragraph input separate.
    parts = re.split(
        r"(?<!\bMr\.)(?<!\bMs\.)(?<!\bDr\.)(?<!\be\.g\.)(?<!\bi\.e\.)(?<=[.!?])\s+(?=[\"'“‘(A-Z0-9])",
        normalized,
    )
    return [part for part in parts if part]


def chunks(pages):
    result = []
    length = 0
    for page, raw, *metadata in pages:
        length += len(raw)
        if length > MAX_TEXT:
            raise ValueError("Extracted text exceeds the document limit")
        section = metadata[0] if metadata else None
        current = []
        for paragraph in re.split(r"\r?\n\s*\r?\n", raw):
            units = sentences(paragraph)
            if not units:
                continue
            for unit in units:
                # Pathological long lines are split only at word boundaries.
                pieces = []
                while len(unit) > CHUNK_TARGET:
                    boundary = unit.rfind(" ", 0, CHUNK_TARGET + 1)
                    if boundary < 0:
                        boundary = unit.find(" ", CHUNK_TARGET)
                    if boundary < 0:
                        break
                    pieces.append(unit[:boundary])
                    unit = unit[boundary + 1 :]
                for piece in [*pieces, unit]:
                    if len(piece.encode("utf-8")) > 16_000:
                        raise ValueError("An unbroken text sequence exceeds the extraction limit")
                    if current and len(" ".join([*current, piece])) > CHUNK_TARGET:
                        result.append((page, " ".join(current), section))
                        overlap = current[-1]
                        current = (
                            [overlap]
                            if len(overlap) <= 200 and len(overlap) + 1 + len(piece) <= CHUNK_TARGET
                            else []
                        )
                    current.append(piece)
        if current:
            result.append((page, " ".join(current), section))
    if not result:
        raise ValueError("No extractable text found. Scanned documents require OCR.")
    return result


@lru_cache(maxsize=1)
def semantic_model():
    from sentence_transformers import SentenceTransformer

    return SentenceTransformer(
        os.getenv("EMBEDDING_MODEL", "sentence-transformers/all-MiniLM-L6-v2"), device="cpu"
    )


def encode(texts):
    if os.getenv("EMBEDDING_MODE", "semantic") == "semantic":
        return np.ascontiguousarray(
            semantic_model().encode(texts, normalize_embeddings=True), dtype="float32"
        )
    rows = np.zeros((len(texts), 1024), dtype="float32")
    for row, text in zip(rows, texts, strict=True):
        for term in re.findall(r"\w{2,}", text.casefold()):
            value = int.from_bytes(hashlib.blake2s(term.encode(), digest_size=4).digest(), "big")
            row[value % 1024] += 1
    faiss.normalize_L2(rows)
    return rows


def serialize(chunk, name):
    return {"id": chunk.id, "name": name, "page": chunk.page, "text": chunk.text, "section": chunk.section}


def retrieve(db, workspace_id, prompt, document_ids=None, limit=5):
    query_terms = terms(prompt)
    if not query_terms:
        return []
    semantic = os.getenv("EMBEDDING_MODE", "semantic") == "semantic"
    statement = (
        select(Chunk, Document.name)
        .join(Document, Chunk.document_id == Document.id)
        .where(Document.workspace_id == workspace_id, Document.status == "ready")
        .order_by(Chunk.id)
        .limit(512 if portfolio() else 5000)
    )
    if document_ids:
        statement = statement.where(Document.id.in_(document_ids))
    records = list(db.execute(statement))
    if not records:
        return []
    query = encode([prompt])
    records = [
        (chunk, name)
        for chunk, name in records
        if len(chunk.embedding) == query.shape[1] and (semantic or query_terms & terms(chunk.text))
    ]
    if not records:
        return []
    vectors = np.ascontiguousarray([chunk.embedding for chunk, _ in records], dtype="float32")
    index = faiss.IndexFlatIP(query.shape[1])
    index.add(vectors)
    scores, indices = index.search(query, min(limit * 5, len(records)))
    candidates = []
    for score, position in zip(scores[0], indices[0], strict=True):
        if position < 0 or score < (0.28 if semantic else 0.10):
            continue
        source = serialize(*records[position])
        coverage = len(query_terms & terms(source["text"])) / len(query_terms)
        candidates.append((float(score) + 0.2 * coverage, source))
    candidates.sort(key=lambda item: (-item[0], item[1]["id"]))
    selected = []
    seen = set()
    score_floor = candidates[0][0] * 0.55 if candidates else 0
    for score, source in candidates:
        key = (source["name"], source["text"])
        if key in seen or score < score_floor:
            continue
        seen.add(key)
        selected.append({**source, "score": round(score, 3)})
        if len(selected) == limit:
            break
    return selected
