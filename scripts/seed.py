"""Idempotently upload the synthetic portfolio documents to an existing account."""

import argparse
import getpass
import json
import mimetypes
import urllib.error
import urllib.request
import uuid
from pathlib import Path


def request(base, path, *, payload=None, token=None, body=None, content_type=None):
    headers = {"X-Aureon-Client": "browser"}
    if token:
        headers["Authorization"] = "Bearer " + token
    if payload is not None:
        body = json.dumps(payload).encode()
        content_type = "application/json"
    if content_type:
        headers["Content-Type"] = content_type
    with urllib.request.urlopen(urllib.request.Request(base + path, data=body, headers=headers), timeout=30) as response:
        return json.loads(response.read())


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("email", help="Email of a registered local account")
    parser.add_argument("--url", default="http://localhost:8000/api/v1")
    args = parser.parse_args()
    base = args.url.rstrip("/")
    token = request(base, "/auth/login", payload={"email": args.email, "password": getpass.getpass()})["access_token"]
    name = "Northbridge Operations Demo"
    workspace = next((item for item in request(base, "/workspaces", token=token) if item["name"] == name), None)
    if workspace is None:
        workspace = request(base, "/workspaces", token=token, payload={"name": name})
    for source in sorted((Path(__file__).resolve().parent.parent / "sample-data").iterdir()):
        if source.suffix not in {".txt", ".csv"}:
            continue
        boundary = uuid.uuid4().hex
        mime = mimetypes.guess_type(source.name)[0]
        header = (f'--{boundary}\r\nContent-Disposition: form-data; name="file"; filename="{source.name}"\r\n'
                  f'Content-Type: {mime}\r\n\r\n')
        body = header.encode() + source.read_bytes() + f"\r\n--{boundary}--\r\n".encode()
        try:
            request(base, f"/workspaces/{workspace['id']}/documents", token=token, body=body,
                    content_type="multipart/form-data; boundary=" + boundary)
            print("Queued", source.name)
        except urllib.error.HTTPError as exc:
            if exc.code != 409:
                raise
            print("Already uploaded", source.name)


if __name__ == "__main__":
    main()

