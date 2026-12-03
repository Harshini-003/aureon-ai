"""Copy existing filesystem documents into MySQL without replacing content."""

import hashlib
import re

from sqlalchemy import select

from .db import Document, DocumentBody, Session
from .documents import MAX_UPLOAD, STORAGE


def main():
    imported = 0
    with Session() as db:
        ids = list(db.scalars(select(Document.id).where(~Document.id.in_(select(DocumentBody.document_id)))))
    for document_id in ids:
        with Session.begin() as db:
            document = db.scalar(select(Document).where(Document.id == document_id).with_for_update())
            if not document or db.get(DocumentBody, document_id):
                continue
            if not re.fullmatch(r"[a-f0-9]{32}\.(pdf|docx|txt|csv)", document.storage_key):
                raise SystemExit(f"Document {document_id} has an invalid storage key")
            path = STORAGE / document.storage_key
            if not path.is_file():
                raise SystemExit(f"File unavailable for document {document_id}")
            with path.open("rb") as source:
                body = source.read(MAX_UPLOAD + 1)
            if len(body) > MAX_UPLOAD or hashlib.sha256(body).hexdigest() != document.checksum:
                raise SystemExit(f"Size or checksum mismatch for document {document_id}")
            db.add(DocumentBody(document_id=document_id, body=body))
            imported += 1
    print(f"Stored {imported} document bodies. Source files were preserved.")


if __name__ == "__main__":
    main()
