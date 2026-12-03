from datetime import datetime, timezone

from sqlalchemy import Boolean, ForeignKey, Integer, String, Text, DateTime, UniqueConstraint, false
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from .db import Base


def now():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    username: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(128))
    demo_seeded: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())   # built-in demo project given once
    graphify_demo_seeded: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    llm_model: Mapped[str | None] = mapped_column(String(64), nullable=True)      # chosen Claude model (None = server default)
    llm_key_enc: Mapped[str | None] = mapped_column(Text, nullable=True)          # Anthropic API key, Fernet-encrypted
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)


class Project(Base):
    __tablename__ = "projects"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    repos: Mapped[list["Repo"]] = relationship(back_populates="project", cascade="all, delete-orphan", order_by="Repo.id")


class Repo(Base):
    __tablename__ = "repos"
    __table_args__ = (UniqueConstraint("project_id", "name"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    name: Mapped[str] = mapped_column(String(120))
    source_type: Mapped[str] = mapped_column(String(16))      # upload | github | demo (built-in: stored wiki, no source code)
    source: Mapped[str] = mapped_column(Text)                  # original file name or URL
    status: Mapped[str] = mapped_column(String(32), default="added")
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    project: Mapped[Project] = relationship(back_populates="repos")


class Trace(Base):
    __tablename__ = "traces"
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    project_id: Mapped[int] = mapped_column(ForeignKey("projects.id", ondelete="CASCADE"), index=True)
    mode: Mapped[str] = mapped_column(String(16), default="real")       # real | demo
    status: Mapped[str] = mapped_column(String(16), default="queued")   # queued | running | done | failed
    step: Mapped[str] = mapped_column(String(64), default="")
    progress: Mapped[int] = mapped_column(Integer, default=0)            # 0-100
    log: Mapped[str] = mapped_column(Text, default="")
    repos: Mapped[list] = mapped_column(JSONB, default=list)             # repo names traced
    options: Mapped[dict] = mapped_column(JSONB, default=dict)           # {reuse_wikis, sources: [{name, source_type, source}]}
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class TraceResult(Base):
    __tablename__ = "trace_results"
    __table_args__ = (UniqueConstraint("trace_id", "kind"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trace_id: Mapped[int] = mapped_column(ForeignKey("traces.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(32))   # services | payloads | graph | verification | service_map_md | verification_md
    data: Mapped[dict] = mapped_column(JSONB)


class Decision(Base):
    __tablename__ = "decisions"
    __table_args__ = (UniqueConstraint("trace_id", "item_key"),)
    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    trace_id: Mapped[int] = mapped_column(ForeignKey("traces.id", ondelete="CASCADE"), index=True)
    item_key: Mapped[str] = mapped_column(Text)
    choice: Mapped[dict] = mapped_column(JSONB)      # {"service": ..., "endpoint": ...} or {"none": true}
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    decided_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=now)
