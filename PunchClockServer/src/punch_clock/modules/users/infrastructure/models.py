from datetime import datetime
from uuid import UUID

from sqlalchemy import Boolean, ForeignKey, Integer, String, true
from sqlalchemy.orm import Mapped, mapped_column, relationship

from punch_clock.core.database import Base, UtcDateTime


class UserRoleModel(Base):
    __tablename__ = "user_roles"

    user_id: Mapped[UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"),
        primary_key=True,
    )
    role_name: Mapped[str] = mapped_column(ForeignKey("roles.name"), primary_key=True)


class UserModel(Base):
    __tablename__ = "users"

    id: Mapped[UUID] = mapped_column(primary_key=True)
    full_name: Mapped[str] = mapped_column(String(150))
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    phone_number: Mapped[str | None] = mapped_column(String(30))
    password_hash: Mapped[str] = mapped_column(String(255))
    created_at: Mapped[datetime] = mapped_column(UtcDateTime())
    is_active: Mapped[bool] = mapped_column(Boolean(), default=True, server_default=true())
    registration_number: Mapped[str | None] = mapped_column(String(20), unique=True, index=True)
    job_title: Mapped[str | None] = mapped_column(String(80))
    department: Mapped[str | None] = mapped_column(String(80))
    manager_id: Mapped[UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), index=True
    )
    registration_status: Mapped[str] = mapped_column(
        String(10), default="Approved", server_default="Approved", index=True
    )
    session_version: Mapped[int] = mapped_column(Integer(), default=0, server_default="0")
    anonymized_at: Mapped[datetime | None] = mapped_column(UtcDateTime(), index=True)
    roles: Mapped[list[UserRoleModel]] = relationship(
        cascade="all, delete-orphan",
        lazy="selectin",
    )
