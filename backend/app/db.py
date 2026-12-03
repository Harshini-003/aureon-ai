import os
from datetime import UTC, datetime

import certifi
from sqlalchemy import JSON, DateTime, ForeignKey, String, Text, UniqueConstraint, create_engine
from sqlalchemy.dialects.mysql import LONGBLOB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL")
if not DATABASE_URL:
    raise RuntimeError("Set DATABASE_URL to the MySQL connection string")

connect_args = {}
if os.getenv("TIDB_TLS") == "true":
    connect_args = {
        "ssl_ca": certifi.where(),
        "ssl_verify_cert": True,
        "ssl_verify_identity": True,
        "connect_timeout": 6,
        "read_timeout": 12,
        "write_timeout": 12,
        "init_command": "SET SESSION tidb_txn_mode = 'pessimistic'",
    }
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_recycle=240,
    pool_size=4,
    max_overflow=2,
    pool_timeout=5,
    connect_args=connect_args,
)
Session = sessionmaker(engine, expire_on_commit=False)


def now():
    return datetime.now(UTC).replace(tzinfo=None)


class Base(DeclarativeBase):
    pass


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    email: Mapped[str] = mapped_column(String(254), unique=True)
    name: Mapped[str] = mapped_column(String(80))
    password: Mapped[str] = mapped_column(String(255))


class Workspace(Base):
    __tablename__ = "workspaces"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(100))


class Membership(Base):
    __tablename__ = "workspace_memberships"
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), primary_key=True)
    role: Mapped[str] = mapped_column(String(24))


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"
    digest: Mapped[str] = mapped_column(String(64), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), index=True)
    expires: Mapped[datetime] = mapped_column(DateTime)
    revoked: Mapped[bool] = mapped_column(default=False)


class Document(Base):
    __tablename__ = "documents"
    __table_args__ = (UniqueConstraint("workspace_id", "checksum"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), index=True)
    name: Mapped[str] = mapped_column(String(220))
    checksum: Mapped[str] = mapped_column(String(64))
    storage_key: Mapped[str] = mapped_column(String(40))
    status: Mapped[str] = mapped_column(String(20), default="queued")
    execution_attempts: Mapped[int] = mapped_column(server_default="0")
    error: Mapped[str | None] = mapped_column(String(240))


class DocumentBody(Base):
    __tablename__ = "document_bodies"
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), primary_key=True)
    body: Mapped[bytes] = mapped_column(LONGBLOB)


class Chunk(Base):
    __tablename__ = "document_chunks"
    id: Mapped[int] = mapped_column(primary_key=True)
    document_id: Mapped[int] = mapped_column(ForeignKey("documents.id", ondelete="CASCADE"), index=True)
    page: Mapped[int]
    section: Mapped[str | None] = mapped_column(String(180))
    text: Mapped[str] = mapped_column(Text)
    embedding: Mapped[list] = mapped_column(JSON)


class Run(Base):
    __tablename__ = "workflow_runs"
    __table_args__ = (UniqueConstraint("previous_run_id", name="uq_workflow_previous_run"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    prompt: Mapped[str] = mapped_column(Text)
    document_ids: Mapped[list] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(20), default="queued")
    execution_attempts: Mapped[int] = mapped_column(server_default="0")
    provider: Mapped[str] = mapped_column(String(20))
    stages: Mapped[list] = mapped_column(JSON, default=list)
    timeline: Mapped[list | None] = mapped_column(JSON)
    previous_run_id: Mapped[int | None] = mapped_column(
        ForeignKey("workflow_runs.id", name="fk_workflow_previous_run")
    )
    report: Mapped[dict | None] = mapped_column(JSON)
    error: Mapped[str | None] = mapped_column(String(240))
    created: Mapped[datetime] = mapped_column(DateTime, default=now)


class Decision(Base):
    __tablename__ = "approval_decisions"
    run_id: Mapped[int] = mapped_column(ForeignKey("workflow_runs.id"), primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    decision: Mapped[str] = mapped_column(String(24))
    note: Mapped[str] = mapped_column(Text)
    created: Mapped[datetime] = mapped_column(DateTime, default=now)


class Audit(Base):
    __tablename__ = "audit_logs"
    id: Mapped[int] = mapped_column(primary_key=True)
    workspace_id: Mapped[int] = mapped_column(ForeignKey("workspaces.id"), index=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    action: Mapped[str] = mapped_column(String(64))
    target_type: Mapped[str | None] = mapped_column(String(24))
    target_id: Mapped[int | None]
    outcome: Mapped[str | None] = mapped_column(String(16))
    created: Mapped[datetime] = mapped_column(DateTime, default=now)


class PortfolioJob(Base):
    __tablename__ = "portfolio_jobs"
    kind: Mapped[str] = mapped_column(String(16), primary_key=True)
    resource_id: Mapped[int] = mapped_column(primary_key=True)
    lease: Mapped[str | None] = mapped_column(String(32))
    available_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    attempts: Mapped[int] = mapped_column(default=0)


class PortfolioLimit(Base):
    __tablename__ = "portfolio_limits"
    key: Mapped[str] = mapped_column(String(96), primary_key=True)
    expires: Mapped[datetime] = mapped_column(DateTime, index=True)
    count: Mapped[int]


def record(db, workspace_id, user_id, action, target_id=None, outcome="success"):
    db.add(
        Audit(
            workspace_id=workspace_id,
            user_id=user_id,
            action=action,
            target_type=action.split(".", 1)[0] if target_id is not None else None,
            target_id=target_id,
            outcome=outcome,
        )
    )
