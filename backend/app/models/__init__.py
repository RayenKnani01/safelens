"""Modèle de données SafeLens (Sprint 0). Voir docs/database.md."""
import enum
from datetime import datetime

from sqlalchemy import JSON, DateTime, Enum, Float, ForeignKey, String, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


class Role(str, enum.Enum):
    inspector = "inspector"
    supervisor = "supervisor"
    hse_manager = "hse_manager"
    admin = "admin"
    viewer = "viewer"


class Severity(str, enum.Enum):
    low = "low"
    medium = "medium"
    high = "high"
    critical = "critical"


class IncidentStatus(str, enum.Enum):
    draft = "draft"
    submitted = "submitted"
    returned = "returned"
    approved = "approved"
    actions_in_progress = "actions_in_progress"
    verification = "verification"
    closed = "closed"


class ActionStatus(str, enum.Enum):
    open = "open"
    in_progress = "in_progress"
    done = "done"
    verified = "verified"


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now())


class Site(Base, TimestampMixin):
    __tablename__ = "sites"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(120), unique=True)
    location: Mapped[str | None] = mapped_column(String(200))
    zones: Mapped[list["Zone"]] = relationship(back_populates="site")


class Zone(Base):
    __tablename__ = "zones"
    id: Mapped[int] = mapped_column(primary_key=True)
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"))
    name: Mapped[str] = mapped_column(String(120))
    site: Mapped[Site] = relationship(back_populates="zones")


class Equipment(Base, TimestampMixin):
    __tablename__ = "equipment"
    id: Mapped[int] = mapped_column(primary_key=True)
    zone_id: Mapped[int] = mapped_column(ForeignKey("zones.id"))
    tag: Mapped[str] = mapped_column(String(40), index=True)
    name: Mapped[str] = mapped_column(String(120))
    type: Mapped[str | None] = mapped_column(String(80))


class User(Base, TimestampMixin):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(200), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[Role] = mapped_column(Enum(Role), default=Role.inspector)
    site_id: Mapped[int | None] = mapped_column(ForeignKey("sites.id"))
    language: Mapped[str] = mapped_column(String(5), default="fr")
    is_active: Mapped[bool] = mapped_column(default=True)


class Incident(Base, TimestampMixin):
    __tablename__ = "incidents"
    id: Mapped[int] = mapped_column(primary_key=True)
    reference: Mapped[str] = mapped_column(String(30), unique=True, index=True)
    title: Mapped[str] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    type: Mapped[str | None] = mapped_column(String(80))
    severity: Mapped[Severity] = mapped_column(Enum(Severity), default=Severity.medium)
    status: Mapped[IncidentStatus] = mapped_column(Enum(IncidentStatus), default=IncidentStatus.draft)
    occurred_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    latitude: Mapped[float | None] = mapped_column(Float)
    longitude: Mapped[float | None] = mapped_column(Float)
    injuries: Mapped[str | None] = mapped_column(String(200))
    immediate_actions: Mapped[str | None] = mapped_column(Text)
    reporter_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    site_id: Mapped[int] = mapped_column(ForeignKey("sites.id"))
    zone_id: Mapped[int | None] = mapped_column(ForeignKey("zones.id"))
    equipment_id: Mapped[int | None] = mapped_column(ForeignKey("equipment.id"))
    client_uuid: Mapped[str | None] = mapped_column(String(36), unique=True)  # id créé hors ligne sur le mobile
    media: Mapped[list["Media"]] = relationship(back_populates="incident")
    actions: Mapped[list["CorrectiveAction"]] = relationship(back_populates="incident")


class Media(Base, TimestampMixin):
    __tablename__ = "media"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"))
    kind: Mapped[str] = mapped_column(String(10))  # photo | video | audio
    object_key: Mapped[str] = mapped_column(String(300))  # chemin dans MinIO
    transcript: Mapped[str | None] = mapped_column(Text)
    detections: Mapped[list | None] = mapped_column(JSON)  # [{label, confidence, box}]
    incident: Mapped[Incident] = relationship(back_populates="media")


class AIResult(Base, TimestampMixin):
    __tablename__ = "ai_results"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"))
    model: Mapped[str] = mapped_column(String(80))
    raw_output: Mapped[dict] = mapped_column(JSON)
    confidence: Mapped[float | None] = mapped_column(Float)


class WorkflowStep(Base, TimestampMixin):
    __tablename__ = "workflow_steps"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"))
    from_status: Mapped[IncidentStatus | None] = mapped_column(Enum(IncidentStatus))
    to_status: Mapped[IncidentStatus] = mapped_column(Enum(IncidentStatus))
    actor_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    comment: Mapped[str | None] = mapped_column(Text)


class CorrectiveAction(Base, TimestampMixin):
    __tablename__ = "corrective_actions"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"))
    description: Mapped[str] = mapped_column(Text)
    owner_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    due_date: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[ActionStatus] = mapped_column(Enum(ActionStatus), default=ActionStatus.open)
    proof_object_key: Mapped[str | None] = mapped_column(String(300))
    verified_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id"))
    incident: Mapped[Incident] = relationship(back_populates="actions")


class Notification(Base, TimestampMixin):
    __tablename__ = "notifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    channel: Mapped[str] = mapped_column(String(20))  # push | email | sms
    message: Mapped[str] = mapped_column(Text)
    is_read: Mapped[bool] = mapped_column(default=False)
