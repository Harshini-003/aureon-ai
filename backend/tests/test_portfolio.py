import os
import uuid
from datetime import timedelta

import pytest
from sqlalchemy import select

from app.db import Document, DocumentBody, PortfolioJob, Session, Workspace, now
from app.documents import validate_portfolio_text
from app.portfolio import Claim, LostLease, allow_request, execute, queue
from app.production import validate_production


def test_hosted_portfolio_requires_tls_and_enrollment(monkeypatch):
    settings = {
        "APP_ENV": "portfolio",
        "APP_ORIGINS": "https://portfolio.example.com",
        "COOKIE_SECURE": "true",
        "DOCUMENT_STORAGE": "mysql",
        "AI_PROVIDER": "demo",
        "EMBEDDING_MODE": "lexical",
        "TIDB_TLS": "true",
        "PORTFOLIO_SIGNUP_CODE": "synthetic-long-enrollment-code",
    }
    for name, value in settings.items():
        monkeypatch.setenv(name, value)
    validate_production()
    monkeypatch.setenv("TIDB_TLS", "false")
    with pytest.raises(RuntimeError, match="TLS"):
        validate_production()
    monkeypatch.setenv("TIDB_TLS", "true")
    monkeypatch.setenv("PORTFOLIO_SIGNUP_CODE", "")
    with pytest.raises(RuntimeError, match="enrollment"):
        validate_production()


@pytest.mark.parametrize(
    ("suffix", "data"),
    [
        (".pdf", b"%PDF-1.7 synthetic"),
        (".docx", b"PK\x03\x04"),
        (".txt", b"%PDF-1.7 disguised as text"),
        (".txt", b"a\x00b"),
        (".txt", b"<script>example</script>"),
        (".txt", b"a" * (16 * 1024 + 1)),
        (".csv", b'"unterminated'),
    ],
)
def test_portfolio_rejects_unsupported_uploads(suffix, data):
    with pytest.raises(ValueError):
        validate_portfolio_text(suffix, data)


def test_portfolio_accepts_synthetic_inert_text():
    validate_portfolio_text(".txt", "Supplier risk remains material.\n".encode())
    validate_portfolio_text(".csv", b"Metric,Value\nExposure,62%\n")


@pytest.mark.skipif(
    os.getenv("AUREON_PORTFOLIO_TEST_DB") != "true", reason="Requires isolated portfolio TiDB"
)
def test_database_execution_and_fencing():
    body = b"Supplier concentration remains material."
    token = uuid.uuid4().hex
    with Session.begin() as db:
        space = Workspace(name="Synthetic lease test")
        db.add(space)
        db.flush()
        doc = Document(
            workspace_id=space.id,
            name="lease.txt",
            checksum=uuid.uuid4().hex,
            storage_key=uuid.uuid4().hex + ".txt",
        )
        db.add(doc)
        db.flush()
        document_id = doc.id
        db.add(DocumentBody(document_id=document_id, body=body))
        queue(db, "document", document_id)
        job = db.get(PortfolioJob, ("document", document_id))
        job.lease, job.available_at, job.attempts = token, now() + timedelta(seconds=170), 2
    with Session.begin() as db:
        with pytest.raises(LostLease):
            Claim("document", document_id, "stale-lease", 1).guard(db)
    execute(Claim("document", document_id, token, 2))
    with Session() as db:
        assert db.get(Document, document_id).status == "ready"
        assert db.get(PortfolioJob, ("document", document_id)) is None
        assert db.scalar(select(DocumentBody.body).where(DocumentBody.document_id == document_id)) == body
    key = "synthetic:" + uuid.uuid4().hex
    assert allow_request(key, 2, 60)
    assert allow_request(key, 2, 60)
    assert not allow_request(key, 2, 60)
