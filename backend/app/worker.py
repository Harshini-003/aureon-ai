import os
from contextlib import contextmanager
from pathlib import Path
from time import monotonic

from celery import Celery
from celery.exceptions import SoftTimeLimitExceeded
from sqlalchemy import delete, select, text
from sqlalchemy.exc import SQLAlchemyError

from .db import Chunk, Document, DocumentBody, Run, Session, engine, now, record
from .documents import STORAGE, chunks, encode, extract, validate_portfolio_text
from .portfolio import LostLease
from .production import portfolio, validate_production
from .scanning import ScannerUnavailable, UnsafeUpload, scan
from .workflow import STAGES, ProviderFailure, graph

validate_production()
worker = Celery("aureon", broker=os.getenv("REDIS_URL", "redis://localhost:6379/0"))
worker.conf.update(
    task_acks_late=True,
    task_reject_on_worker_lost=True,
    broker_connection_retry_on_startup=True,
    worker_prefetch_multiplier=1,
    broker_transport_options={"visibility_timeout": 180, "socket_connect_timeout": 4, "socket_timeout": 5},
)
MAX_ATTEMPTS = 3


@worker.task(bind=True, max_retries=2, soft_time_limit=95, time_limit=105)
def process_document(self, document_id):
    with execution_lock("document", document_id) as acquired:
        if acquired:
            index_document(self, document_id)


def index_document(task, document_id, guard=lambda _db: None):
    with Session() as db:
        document = db.scalar(select(Document).where(Document.id == document_id).with_for_update())
        if not document or document.status != "queued":
            return
        guard(db)
        document.execution_attempts += 1
        db.commit()
        try:
            if document.execution_attempts > MAX_ATTEMPTS:
                raise ValueError("Indexing exhausted its recovery attempts. Re-index to retry.")
            document = db.scalar(select(Document).where(Document.id == document_id).with_for_update())
            if not document or document.status != "queued":
                return
            with db.begin_nested():
                stored = db.get(DocumentBody, document.id)
                body = stored.body if stored else (STORAGE / document.storage_key).read_bytes()
                suffix = Path(document.storage_key).suffix
                if portfolio():
                    validate_portfolio_text(suffix, body)
                else:
                    scan(body)
                items = chunks(extract(body, suffix))
                vectors = encode([text for _, text, _ in items])
                guard(db)
                db.execute(delete(Chunk).where(Chunk.document_id == document_id))
                db.add_all(
                    [
                        Chunk(
                            document_id=document_id,
                            page=page,
                            text=text,
                            section=section,
                            embedding=vector.tolist(),
                        )
                        for (page, text, section), vector in zip(items, vectors, strict=True)
                    ]
                )
                document.status = "ready"
        except ScannerUnavailable as exc:
            if document.execution_attempts < MAX_ATTEMPTS:
                raise task.retry(countdown=5 * document.execution_attempts, exc=exc) from exc
            document.status, document.error = "failed", "Document scanning is unavailable. Re-index to retry."
        except UnsafeUpload:
            document.status, document.error = "failed", "The document did not pass malware scanning."
        except SoftTimeLimitExceeded:
            document.status, document.error = "failed", "Document processing timed out"
        except UnicodeError:
            document.status, document.error = "failed", "Text files must use UTF-8 encoding"
        except ValueError as exc:
            document.status, document.error = "failed", str(exc)[:240]
        except (LostLease, SQLAlchemyError):
            raise
        except Exception:  # Parser or model failures are reported without file contents.
            document.status, document.error = "failed", "Document could not be processed"
        guard(db)
        record(
            db,
            document.workspace_id,
            None,
            "document." + document.status,
            document.id,
            "success" if document.status == "ready" else "failure",
        )
        db.commit()


@worker.task(soft_time_limit=95, time_limit=105)
def execute_run(run_id):
    with execution_lock("run", run_id) as acquired:
        if acquired:
            process_run(run_id)


@contextmanager
def execution_lock(kind, item_id):
    # Hold a connection-level lock while stage commits release row locks.
    lock = {"key": f"aureon:{engine.url.database}:{kind}:{item_id}"}
    with engine.connect() as connection:
        if connection.scalar(text("SELECT GET_LOCK(:key, 0)"), lock) != 1:
            yield False
            return
        try:
            yield True
        finally:
            try:
                connection.execute(text("SELECT RELEASE_LOCK(:key)"), lock)
            except Exception:
                connection.invalidate()


def process_run(run_id, guard=lambda _db: None):
    with Session() as db:
        run = db.scalar(select(Run).where(Run.id == run_id).with_for_update())
        if not run or run.status not in {"queued", "running"}:
            return
        guard(db)
        run.execution_attempts += 1
        if run.execution_attempts > MAX_ATTEMPTS:
            run.status, run.error = "failed", "Workflow exhausted its recovery attempts."
            record(db, run.workspace_id, None, "workflow.failed", run.id, "failure")
            db.commit()
            return
        run.status, run.stages, run.timeline = "running", [], []
        names = [name for name, _ in STAGES]
        begin_stage(run, names[0])
        started = monotonic()
        record(db, run.workspace_id, None, "workflow.started", run.id)
        db.commit()
        state = {
            "prompt": run.prompt,
            "workspace_id": run.workspace_id,
            "document_ids": run.document_ids,
            "provider": run.provider,
        }
        try:
            for update in graph.stream(state, config={"recursion_limit": 10}, stream_mode="updates"):
                for name, result in update.items():
                    guard(db)
                    finish_stage(run, started, "completed")
                    run.stages = [*run.stages, name]
                    if "report" in result:
                        run.report, run.status = result["report"], "review"
                        record(db, run.workspace_id, None, "workflow.review", run.id)
                    elif len(run.stages) < len(names):
                        begin_stage(run, names[len(run.stages)])
                        started = monotonic()
                    db.commit()
        except SoftTimeLimitExceeded:
            guard(db)
            fail_run(db, run, started, "Workflow execution timed out.")
        except ProviderFailure as exc:
            guard(db)
            fail_run(db, run, started, str(exc))
        except (LostLease, SQLAlchemyError):
            raise
        except Exception:
            guard(db)
            fail_run(db, run, started, "Workflow failed. Check the worker and indexing configuration.")


def begin_stage(run, name):
    run.timeline = [*run.timeline, {"name": name, "status": "running", "started": now().isoformat() + "Z"}]


def finish_stage(run, started, status, error=None):
    run.timeline = [
        *run.timeline[:-1],
        {
            **run.timeline[-1],
            "status": status,
            "duration_ms": round((monotonic() - started) * 1000),
            "finished": now().isoformat() + "Z",
            "error": error,
        },
    ]


def fail_run(db, run, started, message):
    run.status, run.error = "failed", message
    finish_stage(run, started, "failed", message)
    record(db, run.workspace_id, None, "workflow.failed", run.id, "failure")
    db.commit()
