import uuid
from datetime import UTC, datetime

from sqlalchemy import DateTime, ForeignKey, Integer, JSON, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base

EXPERIMENT_TRACKS = ("computational", "wetlab")
EXPERIMENT_STATUSES = ("planned", "running", "completed", "failed", "invalidated")


class ExperimentRun(Base):
    __tablename__ = "experiment_runs"

    id: Mapped[str] = mapped_column(
        String(36), primary_key=True, default=lambda: str(uuid.uuid4())
    )
    project_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("projects.id", ondelete="CASCADE"),
        index=True,
    )
    ticket_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("research_tickets.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    round_number: Mapped[int] = mapped_column(Integer, default=1, server_default="1")
    track: Mapped[str] = mapped_column(
        String(24), default="computational", server_default="computational", index=True
    )
    title: Mapped[str] = mapped_column(String(500))
    status: Mapped[str] = mapped_column(
        String(24), default="completed", server_default="completed", index=True
    )
    hypothesis_object_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("research_objects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    protocol_object_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("research_objects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    baseline_object_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("research_objects.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    parent_run_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("experiment_runs.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    config_json: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}")
    metrics_json: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    anomalies_json: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    artifacts_json: Mapped[list] = mapped_column(JSON, default=list, server_default="[]")
    provenance_json: Mapped[dict] = mapped_column(JSON, default=dict, server_default="{}")
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    failure_log: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_by: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(UTC),
        server_default=func.now(),
        onupdate=lambda: datetime.now(UTC),
    )

    creator: Mapped["User | None"] = relationship(foreign_keys=[created_by])
