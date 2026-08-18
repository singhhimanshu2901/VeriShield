"""
database.py
-----------
Module 5: Persistence & Dispatch Layer.

Defines the audit database schema (SQLAlchemy ORM) and helper functions to
save a completed analysis run. Uses SQLite by default; DATABASE_URL in
.env can be changed to a PostgreSQL connection string for production.
"""

import datetime as dt
import json
import uuid

from sqlalchemy import Column, DateTime, Float, ForeignKey, String, Text, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, relationship

from config import settings


class Base(DeclarativeBase):
    pass


class Profile(Base):
    __tablename__ = "profiles"
    profile_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    url = Column(String, nullable=False, index=True)
    handle = Column(String, nullable=True)
    created_at = Column(DateTime, default=dt.datetime.utcnow)

    snapshots = relationship("Snapshot", back_populates="profile")


class Snapshot(Base):
    __tablename__ = "snapshots"
    snapshot_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    profile_id = Column(String, ForeignKey("profiles.profile_id"))
    timestamp = Column(DateTime, default=dt.datetime.utcnow)
    raw_metadata_json = Column(Text)

    profile = relationship("Profile", back_populates="snapshots")


class Detection(Base):
    __tablename__ = "detections"
    detection_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    snapshot_id = Column(String, ForeignKey("snapshots.snapshot_id"))
    tier1_score = Column(Float)
    threshold = Column(Float)
    escalated = Column(String)  # "true"/"false"
    features_json = Column(Text)


class Forensic(Base):
    __tablename__ = "forensics"
    forensic_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    snapshot_id = Column(String, ForeignKey("snapshots.snapshot_id"))
    threat_type = Column(String)
    confidence = Column(Float)
    evidence_json = Column(Text)
    recommended_action = Column(String)


class AuditEvent(Base):
    __tablename__ = "audit_events"
    event_id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    actor = Column(String, default="system")
    action = Column(String)
    timestamp = Column(DateTime, default=dt.datetime.utcnow)
    details_json = Column(Text)


_engine = None


def get_engine():
    global _engine
    if _engine is None:
        _engine = create_engine(settings.DATABASE_URL, echo=False)
        Base.metadata.create_all(_engine)
    return _engine


def save_analysis_result(
    url: str,
    raw_metadata: dict,
    features: dict,
    tier1_score: float,
    threshold: float,
    escalated: bool,
    forensic_verdict: dict | None,
) -> str:
    """
    Persists one full analysis run across the profiles/snapshots/detections/
    forensics tables and writes an audit event. Returns the snapshot_id.
    """
    engine = get_engine()
    with Session(engine) as session:
        profile = Profile(url=url)
        session.add(profile)
        session.flush()

        snapshot = Snapshot(
            profile_id=profile.profile_id,
            raw_metadata_json=json.dumps(raw_metadata, default=str),
        )
        session.add(snapshot)
        session.flush()

        detection = Detection(
            snapshot_id=snapshot.snapshot_id,
            tier1_score=tier1_score,
            threshold=threshold,
            escalated=str(escalated),
            features_json=json.dumps(features),
        )
        session.add(detection)

        if forensic_verdict:
            forensic = Forensic(
                snapshot_id=snapshot.snapshot_id,
                threat_type=forensic_verdict.get("threat_type"),
                confidence=forensic_verdict.get("confidence"),
                evidence_json=json.dumps(forensic_verdict.get("evidence_points", [])),
                recommended_action=forensic_verdict.get("recommended_action"),
            )
            session.add(forensic)

        audit = AuditEvent(
            action="profile_analysis_completed",
            details_json=json.dumps({
                "url": url,
                "tier1_score": tier1_score,
                "escalated": escalated,
            }),
        )
        session.add(audit)

        session.commit()
        return snapshot.snapshot_id
