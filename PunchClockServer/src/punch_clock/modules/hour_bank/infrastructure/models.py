from datetime import date, datetime
from uuid import UUID

from sqlalchemy import Date, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from punch_clock.core.database import Base, UtcDateTime


class HourBankEntryModel(Base):
    __tablename__ = "hour_bank_entries"
    __table_args__ = (Index("ix_hour_bank_entries_user_id_work_date", "user_id", "work_date"),)

    id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    work_date: Mapped[date] = mapped_column(Date())
    kind: Mapped[str] = mapped_column(String(10))
    seconds: Mapped[int] = mapped_column(Integer())
    reason: Mapped[str] = mapped_column(String(200))
    created_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime())
