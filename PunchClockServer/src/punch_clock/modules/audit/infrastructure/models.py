from datetime import datetime
from uuid import UUID

from sqlalchemy import Index, String, Text, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from punch_clock.core.database import Base, UtcDateTime


class AuditLogModel(Base):
    __tablename__ = "audit_logs"
    __table_args__ = (
        Index("ix_audit_logs_occurred_at", "occurred_at"),
        Index("ix_audit_logs_entity_type_action", "entity_type", "action"),
        Index("ix_audit_logs_subject_user_id", "subject_user_id"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    occurred_at: Mapped[datetime] = mapped_column(UtcDateTime())
    actor_id: Mapped[UUID | None] = mapped_column(Uuid())
    actor_name: Mapped[str] = mapped_column(String(120))
    actor_email: Mapped[str | None] = mapped_column(String(255))
    action: Mapped[str] = mapped_column(String(60))
    entity_type: Mapped[str] = mapped_column(String(30))
    entity_id: Mapped[str | None] = mapped_column(String(40))
    subject_user_id: Mapped[UUID | None] = mapped_column(Uuid())
    subject_name: Mapped[str | None] = mapped_column(String(120))
    details: Mapped[str] = mapped_column(Text())
