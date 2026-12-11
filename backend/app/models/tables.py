from datetime import datetime
from typing import Any

from sqlalchemy import JSON, Boolean, DateTime, ForeignKey, String, Text, UniqueConstraint, func
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class User(TimestampMixin, Base):
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(32))
    must_change_password: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")


class Incident(TimestampMixin, Base):
    __tablename__ = "incidents"
    id: Mapped[int] = mapped_column(primary_key=True)
    title: Mapped[str] = mapped_column(String(255))
    cluster: Mapped[str] = mapped_column(String(128), default="kind")
    namespace: Mapped[str] = mapped_column(String(128), default="default")
    workload: Mapped[str] = mapped_column(String(128), default="")
    severity: Mapped[str] = mapped_column(String(32), default="medium")
    status: Mapped[str] = mapped_column(String(32), default="detected")
    closed_reason: Mapped[str | None] = mapped_column(Text(), nullable=True)
    fingerprint: Mapped[str | None] = mapped_column(String(64), index=True, nullable=True)
    summary: Mapped[str | None] = mapped_column(Text(), nullable=True)
    occurrence_count: Mapped[int] = mapped_column(default=1, server_default="1")
    quiet_scans: Mapped[int] = mapped_column(default=0, server_default="0")
    last_seen: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    anomalies: Mapped[list["Anomaly"]] = relationship(back_populates="incident")
    evidence: Mapped[list["EvidenceItem"]] = relationship(back_populates="incident")
    hypotheses: Mapped[list["Hypothesis"]] = relationship(back_populates="incident")


class Anomaly(TimestampMixin, Base):
    __tablename__ = "anomalies"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"))
    score: Mapped[float]
    features: Mapped[dict[str, Any]] = mapped_column(JSON)
    source: Mapped[str] = mapped_column(String(32), default="model")
    incident: Mapped[Incident] = relationship(back_populates="anomalies")


class EvidenceItem(TimestampMixin, Base):
    __tablename__ = "evidence_items"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"))
    evidence_id: Mapped[str] = mapped_column(String(32))
    source: Mapped[str] = mapped_column(String(32))
    timestamp: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    summary: Mapped[str] = mapped_column(Text)
    raw_excerpt: Mapped[str] = mapped_column(Text)
    content_hash: Mapped[str] = mapped_column(String(64))
    incident: Mapped[Incident] = relationship(back_populates="evidence")
    __table_args__ = (UniqueConstraint("incident_id", "evidence_id"),)


class Hypothesis(TimestampMixin, Base):
    __tablename__ = "hypotheses"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"))
    cause: Mapped[str] = mapped_column(Text)
    confidence: Mapped[float]
    evidence_ids: Mapped[list[str]] = mapped_column(JSON)
    reasoning: Mapped[str] = mapped_column(Text)
    suggested_action: Mapped[str] = mapped_column(Text)
    incident: Mapped[Incident] = relationship(back_populates="hypotheses")


class Remediation(TimestampMixin, Base):
    __tablename__ = "remediations"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"))
    action_name: Mapped[str] = mapped_column(String(64))
    parameters: Mapped[dict[str, Any]] = mapped_column(JSON)
    status: Mapped[str] = mapped_column(String(32), default="pending_approval")
    risk_level: Mapped[str] = mapped_column(String(32), default="medium")


class Approval(TimestampMixin, Base):
    __tablename__ = "approvals"
    id: Mapped[int] = mapped_column(primary_key=True)
    remediation_id: Mapped[int] = mapped_column(ForeignKey("remediations.id"))
    approver_id: Mapped[int] = mapped_column(ForeignKey("users.id"))
    approved: Mapped[bool]
    comment: Mapped[str] = mapped_column(Text, default="")
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))


class Verification(TimestampMixin, Base):
    __tablename__ = "verifications"
    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[int] = mapped_column(ForeignKey("incidents.id"))
    verdict: Mapped[str] = mapped_column(String(32))
    anomaly_score: Mapped[float]
    readiness: Mapped[float]
    error_rate: Mapped[float]
    details: Mapped[dict[str, Any]] = mapped_column(JSON)


class AuditLog(TimestampMixin, Base):
    __tablename__ = "audit_log"
    id: Mapped[int] = mapped_column(primary_key=True)
    actor: Mapped[str] = mapped_column(String(128))
    action: Mapped[str] = mapped_column(String(128))
    incident_id: Mapped[int | None] = mapped_column(ForeignKey("incidents.id"), nullable=True)
    evidence_ids: Mapped[list[str]] = mapped_column(JSON)
    outcome: Mapped[str] = mapped_column(Text)
