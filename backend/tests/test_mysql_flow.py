import os
import time
import uuid

import httpx
import pymupdf
import pytest

BASE = os.getenv("AUREON_INTEGRATION_URL")
pytestmark = pytest.mark.skipif(not BASE, reason="Set AUREON_INTEGRATION_URL to a migrated Compose stack")


def register(client, email):
    response = client.post(
        "/auth/register",
        json={"email": email, "name": "Synthetic User", "password": "synthetic-test-password"},
    )
    assert response.status_code == 201, response.text
    client.headers["Authorization"] = "Bearer " + response.json()["access_token"]


def wait_for(client, path, status):
    deadline = time.monotonic() + 75
    while time.monotonic() < deadline:
        response = client.get(path)
        response.raise_for_status()
        obj = response.json()
        if isinstance(obj, list):
            obj = obj[0]
        assert obj["status"] != "failed", obj
        if obj["status"] == status:
            return obj
        time.sleep(1)
    pytest.fail(f"Timed out waiting for {status} at {path}")


def test_mysql_celery_and_report_flow():
    headers = {"X-Aureon-Client": "browser"}
    with (
        httpx.Client(base_url=BASE, headers=headers) as author,
        httpx.Client(base_url=BASE, headers=headers) as reviewer,
        httpx.Client(base_url=BASE, headers=headers) as viewer,
    ):
        suffix = uuid.uuid4().hex
        author_email = f"analyst-{suffix}@example.com"
        reviewer_email = f"reviewer-{suffix}@example.com"
        viewer_email = f"viewer-{suffix}@example.com"
        assert author.get("/me").status_code == 401
        register(author, author_email)
        refresh_cookie = author.cookies.get("aureon_refresh")
        rotated = author.post("/auth/refresh")
        assert rotated.status_code == 200
        assert author.get("/me").status_code == 401
        author.headers["Authorization"] = "Bearer " + rotated.json()["access_token"]
        assert (
            httpx.post(
                BASE + "/auth/refresh", headers=headers, cookies={"aureon_refresh": refresh_cookie}
            ).status_code
            == 401
        )
        assert (
            author.post(
                "/auth/register",
                json={"email": author_email, "name": "Duplicate", "password": "synthetic-test-password"},
            ).status_code
            == 409
        )
        register(reviewer, reviewer_email)
        register(viewer, viewer_email)
        space = author.post("/workspaces", json={"name": "Synthetic Integration"})
        assert space.status_code == 201
        path = f"/workspaces/{space.json()['id']}"
        assert reviewer.get(path + "/documents").status_code == 404
        assert (
            author.post(path + "/members", json={"email": viewer_email, "role": "viewer"}).status_code == 204
        )
        assert (
            author.post(path + "/members", json={"email": reviewer_email, "role": "reviewer"}).status_code
            == 204
        )
        assert {item["role"] for item in author.get(path + "/members").json()} == {
            "administrator",
            "reviewer",
            "viewer",
        }
        assert reviewer.get(path + "/members").status_code == 403
        upload = author.post(
            path + "/documents",
            files={
                "file": (
                    "risk.txt",
                    b"Supplier risk: one supplier provides 62% of power modules.",
                    "text/plain",
                )
            },
        )
        assert upload.status_code == 202, upload.text
        doc = wait_for(author, path + "/documents", "ready")
        assert reviewer.delete(path + "/documents/" + str(doc["id"])).status_code == 403
        assert (
            reviewer.post(path + "/members", json={"email": author_email, "role": "viewer"}).status_code
            == 403
        )
        assert author.post(path + "/search", json={"prompt": "volcanic geology"}).json() == []
        evidence = author.post(path + "/search", json={"prompt": "supplier risk"}).json()
        assert evidence and evidence[0]["name"] == "risk.txt"
        response = author.post(path + "/runs", json={"prompt": "supplier risk", "document_ids": [doc["id"]]})
        assert response.status_code == 202, response.text
        run_path = path + "/runs/" + str(response.json()["id"])
        run = wait_for(reviewer, run_path, "review")
        assert len(run["stages"]) == 6 and run["report"]["findings"]
        assert len(run["timeline"]) == 6 and all(stage["duration_ms"] >= 0 for stage in run["timeline"])
        assert reviewer.get(run_path + "/pdf").status_code == 409
        assert viewer.get(run_path).status_code == 404
        assert viewer.get(run_path + "/pdf").status_code == 404
        assert viewer.get(path + "/audit").status_code == 403
        decision = {"decision": "approved", "note": "Verified against the synthetic excerpt"}
        assert author.post(run_path + "/decision", json=decision).status_code == 403
        revision_note = {
            "decision": "revision_requested",
            "note": "Identify supplier concentration explicitly",
        }
        assert reviewer.post(run_path + "/decision", json=revision_note).status_code == 204
        assert reviewer.post(run_path + "/decision", json=decision).status_code == 409
        revised = {"prompt": "supplier concentration risk", "document_ids": [doc["id"]]}
        assert reviewer.post(run_path + "/revision", json=revised).status_code == 403
        revision = author.post(run_path + "/revision", json=revised)
        assert revision.status_code == 202, revision.text
        assert author.post(run_path + "/revision", json=revised).status_code == 409
        revised_path = path + "/runs/" + str(revision.json()["id"])
        assert wait_for(reviewer, revised_path, "review")["previous_run_id"] == run["id"]
        assert reviewer.get(run_path).json()["decision"]["note"] == revision_note["note"]
        assert reviewer.post(revised_path + "/decision", json=decision).status_code == 204
        assert reviewer.post(revised_path + "/decision", json=decision).status_code == 409
        pdf = reviewer.get(revised_path + "/pdf")
        assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
        with pymupdf.open(stream=pdf.content, filetype="pdf") as document:
            report = " ".join(page.get_text() for page in document)
            assert "Approval record" in report and "Unrated severity" in report and "supplier" in report
        assert (
            reviewer.get(revised_path + "/pdf?inline=true")
            .headers["content-disposition"]
            .startswith("inline")
        )
        assert viewer.get(revised_path + "/pdf").status_code == 200
        rejected_run = author.post(path + "/runs", json={"prompt": "supplier risk"}).json()
        rejected_path = path + "/runs/" + str(rejected_run["id"])
        wait_for(reviewer, rejected_path, "review")
        assert reviewer.post(rejected_path + "/decision", json={"decision": "rejected"}).status_code == 422
        assert (
            reviewer.post(
                rejected_path + "/decision", json={"decision": "rejected", "note": "Out of scope"}
            ).status_code
            == 204
        )
        assert reviewer.get(rejected_path + "/pdf").status_code == 409
        audits = reviewer.get(path + "/audit?action=report.&outcome=success").json()
        assert any(
            entry["actor"] == "Synthetic User" and entry["target_id"] == revision.json()["id"]
            for entry in audits
        )
        assert any(entry["action"] == "report.downloaded" for entry in reviewer.get(path + "/audit").json())
        assert reviewer.get(path + "/overview").json()["runs"]["approved"] == 1
        reindex = author.post(path + "/documents/" + str(doc["id"]) + "/reindex")
        assert reindex.status_code == 202
        wait_for(author, path + "/documents", "ready")
        refreshed = author.post(path + "/search", json={"prompt": "supplier risk"}).json()
        assert refreshed and refreshed[0]["id"] != evidence[0]["id"]
        assert author.delete(path + "/documents/" + str(doc["id"])).status_code == 204
        assert author.post(path + "/search", json={"prompt": "supplier risk"}).json() == []
        assert reviewer.post("/auth/logout").status_code == 204
        assert reviewer.get("/me").status_code == 401
