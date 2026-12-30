from datetime import date, datetime
from uuid import UUID

from sqlalchemy import Boolean, Date, Float, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column

from punch_clock.core.database import Base, UtcDateTime


class WorkSiteModel(Base):
    __tablename__ = "work_sites"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    name: Mapped[str] = mapped_column(String(80))
    name_normalized: Mapped[str] = mapped_column(String(80), unique=True)
    latitude: Mapped[float] = mapped_column(Float())
    longitude: Mapped[float] = mapped_column(Float())
    radius_meters: Mapped[int] = mapped_column(Integer())
    is_active: Mapped[bool] = mapped_column(Boolean())


class GeolocationSettingsModel(Base):
    __tablename__ = "geolocation_settings"

    id: Mapped[int] = mapped_column(Integer(), primary_key=True, autoincrement=False)
    mode: Mapped[str] = mapped_column(String(10))


class LocationAcknowledgementModel(Base):
    __tablename__ = "location_acknowledgements"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    notice_version: Mapped[int] = mapped_column(Integer())
    acknowledged_at: Mapped[datetime] = mapped_column(UtcDateTime())


class PunchLocationModel(Base):
    __tablename__ = "punch_locations"
    __table_args__ = (
        Index("ix_punch_locations_user_id_work_date", "user_id", "work_date"),
        Index("ix_punch_locations_status_work_date", "status", "work_date"),
    )

    punch_id: Mapped[UUID] = mapped_column(
        ForeignKey("punches.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    status: Mapped[str] = mapped_column(String(20))
    site_id: Mapped[UUID | None] = mapped_column()
    site_name: Mapped[str | None] = mapped_column(String(80))
    distance_meters: Mapped[int | None] = mapped_column(Integer())
    accuracy_meters: Mapped[int | None] = mapped_column(Integer())
    latitude: Mapped[float | None] = mapped_column(Float())
    longitude: Mapped[float | None] = mapped_column(Float())
    work_date: Mapped[date] = mapped_column(Date())
