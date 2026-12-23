from datetime import date, datetime
from uuid import UUID

from sqlalchemy import Date, ForeignKey, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from punch_clock.core.database import Base, UtcDateTime


class PunchModel(Base):
    __tablename__ = "punches"
    __table_args__ = (
        UniqueConstraint("user_id", "work_date", "type", name="uq_punches_user_date_type"),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    type: Mapped[str] = mapped_column(String(20))
    punched_at: Mapped[datetime] = mapped_column(UtcDateTime())
    work_date: Mapped[date] = mapped_column(Date())
    origin: Mapped[str] = mapped_column(String(12), nullable=False, server_default="Clock")
