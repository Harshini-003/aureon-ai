import io
import json
from datetime import timedelta

import httpx
import jwt
import pymupdf
import pytest
from docx import Document as WordDocument

from app.db import now
from app.documents import chunks, encode, extract, validate_upload
from app.security import PASSWORD, SECRET, verify_password
from app.workflow import Draft, Finding, ProviderFailure, demo_draft, draft_with_provider, graph, verify


@pytest.mark.parametrize(
    "name,mime,body",
    [
        ("x.pdf", "application/pdf", b"wrong"),
        ("x.txt", "text/plain", b""),
        ("x.html", "text/html", b"hello"),
        ("x.docx", "text/plain", b"hello"),
    ],
)
def test_reject_invalid_upload(name, mime, body):
    with pytest.raises(ValueError):
        validate_upload(name, mime, body)


def test_extract_and_chunk_csv():
    data = b"period,margin\nQ3,28%\n"
    assert validate_upload("summary.csv", "text/csv", data) == ".csv"
    assert chunks(extract(data, ".csv")) == [(1, "period | margin Q3 | 28%", "CSV rows")]


def test_pdf_extracts_text_with_page_number():
    with pymupdf.open() as document:
        document.new_page()
        page = document.new_page()
        page.insert_text((40, 50), "Supplier concentration remains material.")
        source = document.tobytes()
    assert chunks(extract(source, ".pdf")) == [(2, "Supplier concentration remains material.", None)]


def test_docx_extracts_paragraphs_and_table_values():
    document = WordDocument()
    document.add_heading("Quarterly review", level=1)
    table = document.add_table(rows=1, cols=2)
    table.cell(0, 0).text = "Gross margin"
    table.cell(0, 1).text = "28%"
    stream = io.BytesIO()
    document.save(stream)
    assert chunks(extract(stream.getvalue(), ".docx")) == [
        (1, "Quarterly review Gross margin | 28%", "Quarterly review")
    ]


def test_chunk_overlap_and_page():
    first_sentence = "The audit found " + "one supplier relationship " * 29 + "in scope."
    overlap = "Exposure is concentrated."
    final = "The follow-up included " + "further validation " * 19 + "this month."
    first, second = chunks([(5, first_sentence + " " + overlap + "\n\n" + final, "Risk review")])
    assert first[0] == second[0] == 5
    assert first[2] == second[2] == "Risk review"
    assert first[1].endswith(overlap) and second[1] == overlap + " " + final


def test_demo_prefers_a_complete_relevant_sentence():
    text = "The assessment begins here. Supplier concentration remains material."
    draft = demo_draft([{"id": 7, "text": text}], "supplier concentration")
    assert draft.findings[0].quote == "Supplier concentration remains material."
    assert draft.findings[0].severity == "unrated"


def test_live_configuration_failure_stays_live(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    with pytest.raises(ProviderFailure, match="credentials"):
        draft_with_provider("groq", "Supplier risk", [])


@pytest.mark.parametrize(
    ("provider", "prefix", "token_field"),
    [
        ("groq", "GROQ", "max_completion_tokens"),
        ("openai", "OPENAI", "max_completion_tokens"),
    ],
)
def test_provider_contract_with_mock_transport(monkeypatch, provider, prefix, token_field):
    monkeypatch.setenv(prefix + "_API_KEY", "synthetic-unit-test")
    monkeypatch.setenv(prefix + "_MODEL", "synthetic-contract-model")

    def post(url, **kwargs):
        body = kwargs["json"]
        assert body["model"] == "synthetic-contract-model"
        assert body[token_field] == 1600 and body["response_format"] == {"type": "json_object"}
        content = json.dumps(
            {"summary": "Synthetic structured assessment", "findings": [], "limitations": []}
        )
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"choices": [{"message": {"content": content}}], "usage": {"total_tokens": 19}},
        )

    monkeypatch.setattr(httpx, "post", post)
    draft, tokens = draft_with_provider(provider, "Synthetic objective", [])
    assert draft.summary == "Synthetic structured assessment" and tokens == 19


def test_empty_document():
    with pytest.raises(ValueError, match="No extractable"):
        chunks([(1, " ")])


def test_lexical_similarity():
    vectors = encode(["supplier delay risk", "supplier risk", "quarterly margin"])
    assert vectors[0] @ vectors[1] > vectors[0] @ vectors[2]


def test_citation_verification():
    evidence = [{"id": 5, "text": "Supplier provides 62% of the modules."}]
    supported = demo_draft(evidence).findings[0]
    fabricated = Finding(claim="Fabricated finding", evidence_id=5, quote="An invented excerpt.")
    report = verify(Draft(summary="Mixed draft", findings=[supported, fabricated], limitations=[]), evidence)
    assert report.findings == [supported]
    assert report.limitations


def test_langgraph_demo_executes_all_stages(monkeypatch):
    from app import workflow

    evidence = [{"id": 5, "name": "Risk.txt", "page": 1, "text": "Supplier provides 62% of the modules."}]

    class EmptySession:
        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def scalars(self, _):
            return [19]

    monkeypatch.setattr(workflow, "Session", EmptySession)
    monkeypatch.setattr(workflow, "retrieve", lambda *args: evidence)
    result = list(
        graph.stream(
            {"workspace_id": 1, "prompt": "Supplier risk", "document_ids": [19], "provider": "demo"},
            stream_mode="updates",
        )
    )
    assert len(result) == 6
    assert result[-1]["Report Generation"]["report"]["findings"][0]["evidence_id"] == 5


def test_password_verification():
    encoded = PASSWORD.hash("long synthetic password")
    assert verify_password("long synthetic password", encoded)
    assert not verify_password("different password", encoded)


def test_expired_access_token_is_rejected():
    expired = jwt.encode({"exp": now() - timedelta(seconds=1)}, SECRET, algorithm="HS256")
    with pytest.raises(jwt.ExpiredSignatureError):
        jwt.decode(expired, SECRET, algorithms=["HS256"])
