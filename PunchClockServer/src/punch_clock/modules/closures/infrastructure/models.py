from datetime import date, datetime, time
from uuid import UUID

from sqlalchemy import Date, ForeignKey, Index, Integer, String, Time
from sqlalchemy.orm import Mapped, mapped_column

from punch_clock.core.database import Base, UtcDateTime


class MonthClosureModel(Base):
    __tablename__ = "month_closures"
    __table_args__ = (Index("ix_month_closures_month", "month", unique=True),)

    id: Mapped[UUID] = mapped_column(primary_key=True)
    month: Mapped[str] = mapped_column(String(7))
    closed_by: Mapped[UUID] = mapped_column(ForeignKey("users.id"))
    closed_at: Mapped[datetime] = mapped_column(UtcDateTime())


class MonthSnapshotModel(Base):
    __tablename__ = "month_snapshots"
    __table_args__ = (
        Index("ix_month_snapshots_closure_id_user_id", "closure_id", "user_id", unique=True),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    closure_id: Mapped[UUID] = mapped_column(ForeignKey("month_closures.id", ondelete="CASCADE"))
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    expected_seconds: Mapped[int] = mapped_column(Integer())
    worked_seconds: Mapped[int] = mapped_column(Integer())
    balance_seconds: Mapped[int] = mapped_column(Integer())
    overtime_seconds: Mapped[int] = mapped_column(Integer())
    deficit_seconds: Mapped[int] = mapped_column(Integer())
    late_seconds: Mapped[int] = mapped_column(Integer())
    early_leave_seconds: Mapped[int] = mapped_column(Integer())
    counted_days: Mapped[int] = mapped_column(Integer())
    days_with_records: Mapped[int] = mapped_column(Integer())
    incomplete_days: Mapped[int] = mapped_column(Integer())
    absence_days: Mapped[int] = mapped_column(Integer())
    unjustified_absence_days: Mapped[int] = mapped_column(Integer())
    holiday_days: Mapped[int] = mapped_column(Integer())
    start_time: Mapped[time] = mapped_column(Time())
    end_time: Mapped[time] = mapped_column(Time())
    lunch_minutes: Mapped[int] = mapped_column(Integer())
    tolerance_minutes: Mapped[int] = mapped_column(Integer())
    work_days: Mapped[str] = mapped_column(String(40))


class MonthSnapshotScheduleModel(Base):
    __tablename__ = "month_snapshot_schedules"

    snapshot_id: Mapped[UUID] = mapped_column(
        ForeignKey("month_snapshots.id", ondelete="CASCADE"), primary_key=True
    )
    effective_from: Mapped[date] = mapped_column(Date(), primary_key=True)
    start_time: Mapped[time] = mapped_column(Time())
    end_time: Mapped[time] = mapped_column(Time())
    lunch_minutes: Mapped[int] = mapped_column(Integer())
    tolerance_minutes: Mapped[int] = mapped_column(Integer())
    work_days: Mapped[str] = mapped_column(String(40))
