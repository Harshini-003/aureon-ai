import hashlib
import logging
import os
import secrets
import uuid
from pathlib import Path
from typing import Literal

from fastapi import APIRouter, Depends, FastAPI, File, HTTPException, Request, Response, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, EmailStr, Field, StringConstraints
from sqlalchemy import func, select, text
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from typing_extensions import Annotated

from .db import Audit, Chunk, Decision, Document, DocumentBody, Membership, Run, User, Workspace, now, record
from .documents import MAX_UPLOAD, STORAGE, retrieve, serialize, validate_upload
from .pdf import executive_pdf
from .portfolio import MAX_DOCUMENTS, MAX_TEXT_UPLOAD, lifespan, queue
from .production import allowed_origins, portfolio, production, validate_production
from .scanning import ScannerUnavailable, scanner_ready
from .security import (
    COOKIE,
    COOKIE_PATH,
    DUMMY_HASH,
    PASSWORD,
    REDIS,
    access,
    browser_request,
    current_user,
    issue_session,
    limit_credentials,
    rate_limit,
    refresh_record,
    session,
    verify_password,
)
from .worker import execute_run, process_document
from .workflow import LIVE_PROVIDERS

validate_production()
app = FastAPI(
    title="AUREON AI",
    version="0.1.0",
    debug=False,
    lifespan=lifespan,
    openapi_url=None if production() and os.getenv("ENABLE_API_DOCS") != "true" else "/openapi.json",
)
api = APIRouter(prefix="/api/v1")
log = logging.getLogger(__name__)
WRITE = {"administrator", "analyst"}
REVIEW = {"administrator", "reviewer"}
Nonblank = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class Login(BaseModel):
    email: EmailStr
    password: str = Field(max_length=128)


class Registration(Login):
    name: Nonblank = Field(max_length=80)
    password: str = Field(min_length=12, max_length=128)
    signup_code: str = Field(default="", max_length=256)


class WorkspaceInput(BaseModel):
    name: Nonblank = Field(max_length=100)


class MemberInput(BaseModel):
    email: EmailStr
    role: Literal["analyst", "reviewer", "viewer"]


class Query(BaseModel):
    prompt: Nonblank = Field(max_length=1500)


class RunInput(Query):
    document_ids: list[int] = Field(default_factory=list, max_length=100)


class DecisionInput(BaseModel):
    decision: Literal["approved", "rejected", "revision_requested"]
    note: str = Field(default="", max_length=1000)


@app.middleware("http")
async def response_headers(request: Request, call_next):
    correlation = uuid.uuid4().hex
    length = request.headers.get("content-length")
    origin = request.headers.get("origin")
    if production() and origin and origin not in allowed_origins():
        response = JSONResponse(status_code=403, content={"detail": "Origin is not permitted"})
    elif (
        request.method == "POST"
        and request.url.path.endswith("/documents")
        and (
            length is None
            or not length.isdecimal()
            or len(length) > 12
            or int(length) > (MAX_TEXT_UPLOAD + 16_384 if portfolio() else MAX_UPLOAD + 65_536)
        )
    ):
        response = JSONResponse(
            status_code=413, content={"detail": "Upload requires a known length and a file of at most 8 MiB"}
        )
    else:
        response = await call_next(request)
    response.headers.update(
        {
            "X-Request-ID": correlation,
            "X-Content-Type-Options": "nosniff",
            "X-Frame-Options": "DENY",
            "Referrer-Policy": "no-referrer",
        }
    )
    if request.url.path.startswith("/api/"):
        response.headers["Cache-Control"] = "no-store"
    if production():
        response.headers["Strict-Transport-Security"] = "max-age=31536000"
    return response


@api.get("/health")
def health():
    return {"status": "ok", "profile": "portfolio" if portfolio() else "standard"}


@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, exc: RequestValidationError):
    errors = [{"field": ".".join(map(str, item["loc"])), "message": item["msg"]} for item in exc.errors()]
    return JSONResponse(status_code=422, content={"detail": "Check the submitted values", "fields": errors})


@api.get("/ready")
def ready(db=Depends(session)):
    try:
        db.execute(text("SELECT 1"))
        if not portfolio():
            REDIS.ping()
            if not scanner_ready():
                raise ScannerUnavailable("Scanner is not ready")
    except Exception:
        raise HTTPException(503, "Service dependencies are not ready") from None
    return {"status": "ready"}


@app.exception_handler(SQLAlchemyError)
async def database_unavailable(_request: Request, _error: SQLAlchemyError):
    return JSONResponse(
        status_code=503, content={"detail": "Database temporarily unavailable. Try again shortly."}
    )


@api.post(
    "/auth/register", status_code=201, dependencies=[Depends(browser_request), Depends(limit_credentials)]
)
def register(data: Registration, response: Response, db=Depends(session)):
    if production() and portfolio():
        if not secrets.compare_digest(
            data.signup_code.encode(), os.environ["PORTFOLIO_SIGNUP_CODE"].encode()
        ):
            raise HTTPException(403, "A valid enrollment code is required")
    elif production() and os.getenv("PUBLIC_REGISTRATION") != "true":
        raise HTTPException(403, "Registration is closed")
    user = User(email=data.email.casefold(), name=data.name, password=PASSWORD.hash(data.password))
    db.add(user)
    try:
        db.flush()
    except IntegrityError as exc:
        raise HTTPException(409, "An account already exists for this email") from exc
    return issue_session(db, user.id, response)


@api.post("/auth/login", dependencies=[Depends(browser_request), Depends(limit_credentials)])
def login(data: Login, response: Response, db=Depends(session)):
    user = db.scalar(select(User).where(User.email == data.email.casefold()))
    valid = verify_password(data.password, user.password if user else DUMMY_HASH)
    if not valid or not user:
        raise HTTPException(401, "Invalid email or password")
    return issue_session(db, user.id, response)


@api.post("/auth/refresh", dependencies=[Depends(browser_request), Depends(limit_credentials)])
def refresh(request: Request, response: Response, db=Depends(session)):
    token = refresh_record(db, request)
    if not token or token.revoked or token.expires < now():
        raise HTTPException(401, "Authentication required")
    token.revoked = True
    return issue_session(db, token.user_id, response)


@api.post("/auth/logout", status_code=204, dependencies=[Depends(browser_request)])
def logout(request: Request, response: Response, db=Depends(session)):
    token = refresh_record(db, request)
    if token:
        token.revoked = True
        db.commit()
    response.delete_cookie(COOKIE, path=COOKIE_PATH)


@api.get("/me")
def me(user=Depends(current_user)):
    return {"id": user.id, "name": user.name, "email": user.email}


@api.get("/workspaces")
def workspaces(user=Depends(current_user), db=Depends(session)):
    rows = db.execute(
        select(Workspace, Membership.role)
        .join(Membership)
        .where(Membership.user_id == user.id)
        .order_by(Workspace.id)
    )
    return [{"id": workspace.id, "name": workspace.name, "role": role} for workspace, role in rows]


@api.post("/workspaces", status_code=201)
def create_workspace(data: WorkspaceInput, user=Depends(current_user), db=Depends(session)):
    workspace = Workspace(name=data.name)
    db.add(workspace)
    db.flush()
    db.add(Membership(workspace_id=workspace.id, user_id=user.id, role="administrator"))
    record(db, workspace.id, user.id, "workspace.created", workspace.id)
    db.commit()
    return {"id": workspace.id, "name": workspace.name, "role": "administrator"}


@api.post("/workspaces/{workspace_id}/members", status_code=204)
def add_member(workspace_id: int, data: MemberInput, user=Depends(current_user), db=Depends(session)):
    access(db, workspace_id, user, {"administrator"})
    target = db.scalar(select(User).where(User.email == data.email.casefold()))
    if not target:
        raise HTTPException(404, "Registered account not found")
    db.add(Membership(workspace_id=workspace_id, user_id=target.id, role=data.role))
    record(db, workspace_id, user.id, "member.added", target.id)
    try:
        db.commit()
    except IntegrityError as exc:
        raise HTTPException(409, "Account already belongs to this workspace") from exc


@api.get("/workspaces/{workspace_id}/members")
def members(workspace_id: int, user=Depends(current_user), db=Depends(session)):
    access(db, workspace_id, user, {"administrator"})
    results = db.execute(
        select(User, Membership.role)
        .join(Membership, Membership.user_id == User.id)
        .where(Membership.workspace_id == workspace_id)
        .order_by(User.name, User.id)
    )
    return [
        {"id": member.id, "name": member.name, "email": member.email, "role": role}
        for member, role in results
    ]


def document_output(document):
    return {"id": document.id, "name": document.name, "status": document.status, "error": document.error}


def scoped(db, model, workspace_id, item_id):
    item = db.scalar(select(model).where(model.id == item_id, model.workspace_id == workspace_id))
    if not item:
        raise HTTPException(404, "Resource not found")
    return item


@api.get("/workspaces/{workspace_id}/documents")
def documents(workspace_id: int, offset: int = 0, user=Depends(current_user), db=Depends(session)):
    access(db, workspace_id, user)
    return [
        document_output(item)
        for item in db.scalars(
            select(Document)
            .where(Document.workspace_id == workspace_id)
            .order_by(Document.id.desc())
            .offset(max(offset, 0))
            .limit(100)
        )
    ]


@api.post("/workspaces/{workspace_id}/documents", status_code=202)
def upload(workspace_id: int, file: UploadFile = File(...), user=Depends(current_user), db=Depends(session)):
    access(db, workspace_id, user, WRITE)
    rate_limit(f"upload:{user.id}", 12)
    body = file.file.read((MAX_TEXT_UPLOAD if portfolio() else MAX_UPLOAD) + 1)
    name = Path((file.filename or "").replace(chr(92), "/")).name
    if not name or len(name) > 220 or any(ord(character) < 32 or ord(character) == 127 for character in name):
        raise HTTPException(400, "Use a filename of up to 220 characters without control characters")
    try:
        suffix = validate_upload(name, file.content_type, body)
    except ValueError as exc:
        raise HTTPException(400, str(exc)) from exc
    if portfolio():
        db.scalar(select(Workspace).where(Workspace.id == workspace_id).with_for_update())
        existing = list(
            db.scalars(
                select(Document.id)
                .where(Document.workspace_id == workspace_id)
                .limit(MAX_DOCUMENTS)
                .with_for_update()
            )
        )
        if len(existing) >= MAX_DOCUMENTS:
            raise HTTPException(409, "Portfolio workspaces support up to 12 documents")
    document = Document(
        workspace_id=workspace_id,
        name=name[:220],
        checksum=hashlib.sha256(body).hexdigest(),
        storage_key=uuid.uuid4().hex + suffix,
    )
    db.add(document)
    try:
        db.flush()
    except IntegrityError as exc:
        raise HTTPException(409, "This workspace already contains the file") from exc
    path = None
    try:
        if os.getenv("DOCUMENT_STORAGE") == "mysql":
            db.add(DocumentBody(document_id=document.id, body=body))
        else:
            STORAGE.mkdir(parents=True, exist_ok=True)
            path = STORAGE / document.storage_key
            path.write_bytes(body)
        record(db, workspace_id, user.id, "document.uploaded", document.id)
        commit_submission(db, "document", document.id)
    except Exception:
        if path:
            path.unlink(missing_ok=True)
        raise
    enqueue(db, document, process_document)
    return document_output(document)


def enqueue(db, entry, task):
    if portfolio():
        return
    try:
        if os.getenv("TASK_MODE") == "inline":
            task(entry.id)
            db.refresh(entry)
        else:
            task.apply_async(
                args=[entry.id],
                retry=True,
                retry_policy={
                    "max_retries": 2,
                    "interval_start": 0,
                    "interval_step": 0.2,
                    "interval_max": 0.3,
                },
            )
    except Exception:
        log.exception("Unable to dispatch %s", task.name)
        db.rollback()
        entry.status, entry.error = "failed", "The processing service is unavailable"
        kind = "document" if isinstance(entry, Document) else "workflow"
        record(db, entry.workspace_id, None, kind + ".dispatch_failed", entry.id, "failure")
        db.commit()
        raise HTTPException(503, entry.error) from None


def commit_submission(db, kind, resource_id):
    if portfolio():
        queue(db, kind, resource_id)
    db.commit()


@api.get("/workspaces/{workspace_id}/documents/{document_id}/chunks")
def document_chunks(workspace_id: int, document_id: int, user=Depends(current_user), db=Depends(session)):
    access(db, workspace_id, user)
    document = scoped(db, Document, workspace_id, document_id)
    return [
        serialize(chunk, document.name)
        for chunk in db.scalars(
            select(Chunk).where(Chunk.document_id == document.id).order_by(Chunk.id).limit(100)
        )
    ]


@api.delete("/workspaces/{workspace_id}/documents/{document_id}", status_code=204)
def delete_document(workspace_id: int, document_id: int, user=Depends(current_user), db=Depends(session)):
    access(db, workspace_id, user, {"administrator"})
    document = db.scalar(
        select(Document)
        .where(Document.id == document_id, Document.workspace_id == workspace_id)
        .with_for_update()
    )
    if not document:
        raise HTTPException(404, "Resource not found")
    path = STORAGE / document.storage_key
    db.delete(document)
    record(db, workspace_id, user.id, "document.deleted", document_id)
    db.commit()
    try:
        path.unlink(missing_ok=True)
    except OSError:
        log.exception("Unable to remove stored document %d", document_id)


@api.post("/workspaces/{workspace_id}/documents/{document_id}/reindex", status_code=202)
def reindex(workspace_id: int, document_id: int, user=Depends(current_user), db=Depends(session)):
    access(db, workspace_id, user, WRITE)
    document = db.scalar(
        select(Document)
        .where(Document.id == document_id, Document.workspace_id == workspace_id)
        .with_for_update()
    )
    if not document:
        raise HTTPException(404, "Resource not found")
    if document.status == "queued":
        return document_output(document)
    document.status, document.error, document.execution_attempts = "queued", None, 0
    record(db, workspace_id, user.id, "document.reindex_requested", document.id)
    commit_submission(db, "document", document.id)
    enqueue(db, document, process_document)
    return document_output(document)


@api.post("/workspaces/{workspace_id}/search")
def search(workspace_id: int, data: Query, user=Depends(current_user), db=Depends(session)):
    access(db, workspace_id, user)
    rate_limit(f"search:{user.id}", 30)
    return retrieve(db, workspace_id, data.prompt)


def run_output(run, include_report=True):
    return {
        "id": run.id,
        "prompt": run.prompt,
        "status": run.status,
        "provider": run.provider,
        "stages": run.stages,
        "timeline": (run.timeline or []) if include_report else [],
        "author_id": run.user_id,
        "previous_run_id": run.previous_run_id,
        "report": run.report if include_report else None,
        "error": run.error,
        "created": run.created.isoformat() + "Z",
    }


@api.get("/workspaces/{workspace_id}/runs")
def runs(
    workspace_id: int,
    offset: int = 0,
    status: Literal["approved", "review"] | None = None,
    user=Depends(current_user),
    db=Depends(session),
):
    role = access(db, workspace_id, user)
    statement = select(Run).where(Run.workspace_id == workspace_id)
    if role == "viewer":
        statement = statement.where(Run.status == "approved")
    if status:
        statement = statement.where(Run.status == status)
    return [
        run_output(run, include_report=False)
        for run in db.scalars(statement.order_by(Run.id.desc()).offset(max(offset, 0)).limit(100))
    ]


@api.post("/workspaces/{workspace_id}/runs", status_code=202)
def start_run(workspace_id: int, data: RunInput, user=Depends(current_user), db=Depends(session)):
    access(db, workspace_id, user, WRITE)
    return queue_run(db, workspace_id, user, data, os.getenv("AI_PROVIDER", "demo"))


def queue_run(db, workspace_id, user, data, provider, previous_run_id=None):
    rate_limit(f"workflow:{user.id}", 6)
    if provider != "demo":
        configuration = LIVE_PROVIDERS.get(provider)
        if not configuration or not os.getenv(configuration[1] + "_API_KEY"):
            raise HTTPException(503, "The live AI provider is not configured")
        if portfolio():
            rate_limit("portfolio-live", 20, period=86400)
    statement = select(Document.id).where(Document.workspace_id == workspace_id, Document.status == "ready")
    if data.document_ids:
        ids = set(data.document_ids)
        matched = set(db.scalars(statement.where(Document.id.in_(ids))))
        if ids != matched:
            raise HTTPException(400, "Select indexed documents from this workspace")
    elif db.scalar(statement.limit(1)) is None:
        raise HTTPException(409, "Upload and index a document before starting analysis")
    run = Run(
        workspace_id=workspace_id,
        user_id=user.id,
        prompt=data.prompt,
        document_ids=data.document_ids,
        provider=provider,
        previous_run_id=previous_run_id,
    )
    db.add(run)
    db.flush()
    record(
        db,
        workspace_id,
        user.id,
        "workflow.revision_queued" if previous_run_id else "workflow.queued",
        run.id,
    )
    commit_submission(db, "run", run.id)
    enqueue(db, run, execute_run)
    return run_output(run)


@api.get("/workspaces/{workspace_id}/overview")
def overview(workspace_id: int, user=Depends(current_user), db=Depends(session)):
    role = access(db, workspace_id, user)
    statement = select(Run.status, func.count(Run.id)).where(Run.workspace_id == workspace_id)
    if role == "viewer":
        statement = statement.where(Run.status == "approved")
    counts = {status: count for status, count in db.execute(statement.group_by(Run.status))}
    ready_documents = db.scalar(
        select(func.count(Document.id)).where(
            Document.workspace_id == workspace_id, Document.status == "ready"
        )
    )
    return {
        "runs": counts,
        "indexed_documents": ready_documents,
        "provider": os.getenv("AI_PROVIDER", "demo"),
        "retrieval": os.getenv("EMBEDDING_MODE", "semantic"),
        "profile": "portfolio" if portfolio() else "standard",
    }


@api.get("/workspaces/{workspace_id}/runs/{run_id}")
def get_run(workspace_id: int, run_id: int, user=Depends(current_user), db=Depends(session)):
    role = access(db, workspace_id, user)
    run = scoped(db, Run, workspace_id, run_id)
    if role == "viewer" and run.status != "approved":
        raise HTTPException(404, "Resource not found")
    revision_id = db.scalar(select(Run.id).where(Run.previous_run_id == run.id))
    return {**run_output(run), "decision": decision_output(db, run.id), "revision_id": revision_id}


@api.post("/workspaces/{workspace_id}/runs/{run_id}/revision", status_code=202)
def revise(workspace_id: int, run_id: int, data: RunInput, user=Depends(current_user), db=Depends(session)):
    access(db, workspace_id, user, WRITE)
    run = db.scalar(select(Run).where(Run.id == run_id, Run.workspace_id == workspace_id).with_for_update())
    if not run:
        raise HTTPException(404, "Resource not found")
    if run.user_id != user.id:
        raise HTTPException(403, "Only the author can submit a revision")
    if run.status != "revision_requested" or db.scalar(select(Run.id).where(Run.previous_run_id == run_id)):
        raise HTTPException(409, "This run cannot receive another revision")
    if "document_ids" not in data.model_fields_set:
        data = data.model_copy(update={"document_ids": run.document_ids})
    return queue_run(db, workspace_id, user, data, run.provider, run.id)


def decision_output(db, run_id):
    entry = db.execute(
        select(Decision, User.name).join(User, Decision.user_id == User.id).where(Decision.run_id == run_id)
    ).one_or_none()
    if entry:
        decision, reviewer = entry
        return {
            "reviewer": reviewer,
            "reviewer_id": decision.user_id,
            "decision": decision.decision,
            "note": decision.note,
            "created": decision.created.isoformat() + "Z",
        }
    return None


@api.post("/workspaces/{workspace_id}/runs/{run_id}/decision", status_code=204)
def decide(
    workspace_id: int, run_id: int, data: DecisionInput, user=Depends(current_user), db=Depends(session)
):
    access(db, workspace_id, user, REVIEW)
    run = db.scalar(select(Run).where(Run.id == run_id, Run.workspace_id == workspace_id).with_for_update())
    if not run:
        raise HTTPException(404, "Resource not found")
    if run.user_id == user.id:
        raise HTTPException(403, "A different reviewer must decide on this report")
    if run.status != "review":
        raise HTTPException(409, "This report is not awaiting a decision")
    note = data.note.strip()
    if data.decision != "approved" and not note:
        raise HTTPException(422, "Provide a review comment for rejection or revision")
    db.add(Decision(run_id=run_id, user_id=user.id, decision=data.decision, note=note))
    run.status = data.decision
    record(db, workspace_id, user.id, "report." + data.decision, run.id)
    db.commit()


@api.get("/workspaces/{workspace_id}/runs/{run_id}/pdf", response_class=Response)
def pdf(
    workspace_id: int, run_id: int, inline: bool = False, user=Depends(current_user), db=Depends(session)
):
    role = access(db, workspace_id, user)
    run = scoped(db, Run, workspace_id, run_id)
    if run.status != "approved" or not run.report:
        if role == "viewer":
            raise HTTPException(404, "Resource not found")
        raise HTTPException(409, "A reviewer must approve this report before release")
    output = executive_pdf(db.get(Workspace, workspace_id), run, decision_output(db, run_id))
    record(db, workspace_id, user.id, "report.previewed" if inline else "report.downloaded", run_id)
    db.commit()
    disposition = "inline" if inline else "attachment"
    return Response(
        output,
        media_type="application/pdf",
        headers={"Content-Disposition": f'{disposition}; filename="aureon-report-{run_id}.pdf"'},
    )


@api.get("/workspaces/{workspace_id}/audit")
def audit(
    workspace_id: int,
    action: str | None = None,
    outcome: Literal["success", "failure"] | None = None,
    user=Depends(current_user),
    db=Depends(session),
):
    access(db, workspace_id, user, REVIEW)
    statement = (
        select(Audit, User.name)
        .outerjoin(User, Audit.user_id == User.id)
        .where(Audit.workspace_id == workspace_id)
    )
    if action:
        statement = statement.where(Audit.action.startswith(action, autoescape=True))
    if outcome:
        statement = statement.where(Audit.outcome == outcome)
    return [
        {
            "id": item.id,
            "action": item.action,
            "created": item.created.isoformat() + "Z",
            "actor": actor or "System",
            "actor_id": item.user_id,
            "target_type": item.target_type,
            "target_id": item.target_id,
            "outcome": item.outcome,
        }
        for item, actor in db.execute(statement.order_by(Audit.id.desc()).limit(100))
    ]


app.include_router(api)
