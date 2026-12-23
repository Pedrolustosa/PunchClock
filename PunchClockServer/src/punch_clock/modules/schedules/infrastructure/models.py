from datetime import datetime, time
from uuid import UUID

from sqlalchemy import ForeignKey, Integer, String, Time
from sqlalchemy.orm import Mapped, mapped_column

from punch_clock.core.database import Base, UtcDateTime


class WorkScheduleModel(Base):
    __tablename__ = "work_schedules"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    start_time: Mapped[time] = mapped_column(Time())
    end_time: Mapped[time] = mapped_column(Time())
    lunch_minutes: Mapped[int] = mapped_column(Integer())
    tolerance_minutes: Mapped[int] = mapped_column(Integer())
    work_days: Mapped[str] = mapped_column(String(60))
    updated_at: Mapped[datetime] = mapped_column(UtcDateTime())
