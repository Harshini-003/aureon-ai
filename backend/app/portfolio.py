"""Durable execution for a single free-tier API process."""

import asyncio
import logging
from contextlib import asynccontextmanager
from dataclasses import dataclass
from datetime import UTC, timedelta
from uuid import uuid4

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.mysql import insert

from .db import Document, PortfolioJob, PortfolioLimit, Run, Session, now, record
from .production import portfolio

LEASE_SECONDS = 180
MAX_CLAIMS = 3
MAX_TEXT_UPLOAD = 16 * 1024
MAX_DOCUMENTS = 12
log = logging.getLogger(__name__)


class LostLease(Exception):
    """The operation can no longer publish results."""


@dataclass(frozen=True)
class Claim:
    kind: str
    resource_id: int
    token: str
    attempts: int

    def guard(self, db):
        with db.no_autoflush:
            row = db.scalar(
                select(PortfolioJob)
                .where(
                    PortfolioJob.kind == self.kind,
                    PortfolioJob.resource_id == self.resource_id,
                    PortfolioJob.lease == self.token,
                    PortfolioJob.available_at > now(),
                )
                .with_for_update()
            )
        if row is None:
            raise LostLease


def queue(db, kind, resource_id):
    # Caller holds the resource transaction. An API crash cannot strand a committed submission.
    job = db.get(PortfolioJob, (kind, resource_id))
    if job is None:
        db.add(PortfolioJob(kind=kind, resource_id=resource_id, available_at=now()))
    else:
        job.lease, job.available_at, job.attempts = None, now(), 0


def claim():
    with Session.begin() as db:
        stamp = now()
        candidate = db.execute(
            select(PortfolioJob.kind, PortfolioJob.resource_id, PortfolioJob.attempts)
            .where(PortfolioJob.available_at <= stamp)
            .order_by(PortfolioJob.available_at, PortfolioJob.resource_id)
            .limit(1)
        ).first()
        if candidate is None:
            return None
        token = uuid4().hex
        result = db.execute(
            update(PortfolioJob)
            .where(
                PortfolioJob.kind == candidate.kind,
                PortfolioJob.resource_id == candidate.resource_id,
                PortfolioJob.available_at <= stamp,
                PortfolioJob.attempts == candidate.attempts,
            )
            .values(
                lease=token,
                available_at=stamp + timedelta(seconds=LEASE_SECONDS),
                attempts=candidate.attempts + 1,
            )
        )
        if result.rowcount == 1:
            return Claim(candidate.kind, candidate.resource_id, token, candidate.attempts + 1)
    return None


def finish(claimed, *, retry=False):
    with Session.begin() as db:
        condition = (
            PortfolioJob.kind == claimed.kind,
            PortfolioJob.resource_id == claimed.resource_id,
            PortfolioJob.lease == claimed.token,
        )
        if retry:
            db.execute(
                update(PortfolioJob)
                .where(*condition)
                .values(lease=None, available_at=now() + timedelta(seconds=15 * claimed.attempts))
            )
        else:
            db.execute(delete(PortfolioJob).where(*condition))


def execute(claimed):
    from .worker import index_document, process_run

    try:
        if claimed.attempts > MAX_CLAIMS:
            with Session.begin() as db:
                model = Document if claimed.kind == "document" else Run
                entry = db.scalar(select(model).where(model.id == claimed.resource_id).with_for_update())
                claimed.guard(db)
                if entry and entry.status in {"queued", "running"}:
                    entry.status, entry.error = (
                        "failed",
                        "Recovery attempts exhausted. Submit the work again.",
                    )
                    record(db, entry.workspace_id, None, claimed.kind + ".failed", entry.id, "failure")
        elif claimed.kind == "document":
            index_document(None, claimed.resource_id, guard=claimed.guard)
        else:
            process_run(claimed.resource_id, guard=claimed.guard)
    except LostLease:
        return
    except Exception:
        # A transient database outage leaves the durable row for a later attempt.
        log.warning("Portfolio job was interrupted; a recovery attempt will follow.")
        finish(claimed, retry=True)
        return
    finish(claimed)


def step():
    claimed = claim()
    if claimed is not None:
        execute(claimed)
        return True
    return False


async def poll():
    while True:
        try:
            if not await asyncio.to_thread(step):
                await asyncio.sleep(8)
        except Exception:
            log.warning("Portfolio queue is temporarily unavailable.")
            await asyncio.sleep(20)


@asynccontextmanager
async def lifespan(_app):
    task = asyncio.create_task(poll()) if portfolio() else None
    try:
        yield
    finally:
        if task:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)


def allow_request(key, cap, period):
    stamp = now()
    window = int(stamp.replace(tzinfo=UTC).timestamp()) // period
    bucket = f"{key}:{window}"
    expires = stamp + timedelta(seconds=period * 2)
    with Session.begin() as db:
        statement = insert(PortfolioLimit).values(key=bucket, count=1, expires=expires)
        db.execute(statement.on_duplicate_key_update(count=PortfolioLimit.count + 1))
        row = db.get(PortfolioLimit, bucket)
        # Keep long-running services from accumulating quota rows.
        if row.count == 1:
            db.execute(delete(PortfolioLimit).where(PortfolioLimit.expires < stamp))
        return row.count <= cap
