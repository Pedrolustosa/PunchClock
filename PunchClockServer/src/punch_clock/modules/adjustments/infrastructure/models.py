from datetime import date, datetime
from uuid import UUID

from sqlalchemy import Date, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from punch_clock.core.database import Base, UtcDateTime


class AdjustmentRequestModel(Base):
    __tablename__ = "adjustment_requests"
    __table_args__ = (
        Index("ix_adjustment_requests_user_id_status", "user_id", "status"),
        Index("ix_adjustment_requests_user_id_work_date", "user_id", "work_date"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    work_date: Mapped[date] = mapped_column(Date())
    kind: Mapped[str] = mapped_column(String(10))
    punch_type: Mapped[str | None] = mapped_column(String(20))
    punch_id: Mapped[UUID | None] = mapped_column(ForeignKey("punches.id", ondelete="SET NULL"))
    requested_at: Mapped[datetime | None] = mapped_column(UtcDateTime())
    reason: Mapped[str] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(12))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime())
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime())
    decided_by: Mapped[UUID | None] = mapped_column(ForeignKey("users.id"))
    decided_at: Mapped[datetime | None] = mapped_column(UtcDateTime())
    decision_note: Mapped[str | None] = mapped_column(String(300))
