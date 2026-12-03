"""Send one synthetic Groq analysis through a configured local Aureon stack."""

import time
import uuid

import httpx


def main():
    with httpx.Client(base_url="http://localhost:8000/api/v1", timeout=20,
                     headers={"X-Aureon-Client": "browser", "Origin": "http://localhost:5173"}) as client:
        account = client.post("/auth/register", json={
            "email": f"groq-smoke-{uuid.uuid4().hex}@example.com",
            "name": "Synthetic Groq verifier",
            "password": uuid.uuid4().hex,
        })
        account.raise_for_status()
        client.headers["Authorization"] = "Bearer " + account.json()["access_token"]
        workspace = client.post("/workspaces", json={"name": "Synthetic live Groq smoke"})
        workspace.raise_for_status()
        base = f"/workspaces/{workspace.json()['id']}"
        overview = client.get(base + "/overview")
        overview.raise_for_status()
        if overview.json()["provider"] != "groq":
            raise SystemExit("Live smoke requires the running stack to select Groq")
        upload = client.post(base + "/documents", files={"file": (
            "synthetic-supplier.txt",
            b"Supplier concentration is high. One supplier provides 62% of power modules. "
            b"A delayed delivery shut down the assembly line for two days.",
            "text/plain",
        )})
        upload.raise_for_status()
        document = upload.json()
        await_status(client, base + "/documents", "ready", document["id"])
        submission = client.post(base + "/runs", json={
            "prompt": "Assess supplier concentration risk and the delayed delivery. Cite the synthetic source.",
            "document_ids": [document["id"]],
        })
        submission.raise_for_status()
        run = await_status(client, base + "/runs/" + str(submission.json()["id"]), "review")
        report = run["report"]
        sources = {item["id"]: item["text"] for item in report["evidence"]}
        assert run["provider"] == "groq" and len(run["stages"]) == 6
        assert report["model_tokens"] and report["findings"]
        assert all(item["severity"] in {"critical", "high", "medium", "low", "unrated"}
                   and item["mitigation"] and item["quote"] in sources.get(item["evidence_id"], "")
                   for item in report["findings"])
        assert client.get(base + "/runs/" + str(run["id"]) + "/pdf").status_code == 409
        print(f"Groq verified: run {run['id']}, six completed stages, {len(report['findings'])} cited findings")


def await_status(client, route, status, row_id=None):
    deadline = time.monotonic() + 120
    while time.monotonic() < deadline:
        response = client.get(route)
        response.raise_for_status()
        item = response.json()
        if row_id is not None:
            item = next(row for row in item if row["id"] == row_id)
        if item["status"] == status:
            return item
        if item["status"] == "failed":
            raise SystemExit(item["error"])
        time.sleep(2)
    raise SystemExit(f"Timed out waiting for {status}")


if __name__ == "__main__":
    main()

