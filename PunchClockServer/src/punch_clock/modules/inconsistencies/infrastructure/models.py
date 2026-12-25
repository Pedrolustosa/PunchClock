from datetime import date, datetime
from uuid import UUID

from sqlalchemy import Date, ForeignKey, Index, String
from sqlalchemy.orm import Mapped, mapped_column

from punch_clock.core.database import Base, UtcDateTime


class InconsistencyDismissalModel(Base):
    __tablename__ = "inconsistency_dismissals"
    __table_args__ = (
        Index(
            "ux_inconsistency_dismissals_user_id_work_date_code",
            "user_id",
            "work_date",
            "code",
            unique=True,
        ),
    )

    id: Mapped[UUID] = mapped_column(primary_key=True)
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    work_date: Mapped[date] = mapped_column(Date())
    code: Mapped[str] = mapped_column(String(40))
    note: Mapped[str | None] = mapped_column(String(200))
    dismissed_by_id: Mapped[UUID]
    dismissed_by_name: Mapped[str] = mapped_column(String(150))
    dismissed_at: Mapped[datetime] = mapped_column(UtcDateTime())
