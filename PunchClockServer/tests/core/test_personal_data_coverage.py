import re
import sys
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import cast

from sqlalchemy import Column, Integer, MetaData, String, Table
from sqlalchemy.ext.asyncio import AsyncSession

import punch_clock.main  # noqa: F401
from punch_clock.core.anonymization import personal_data_erasers
from punch_clock.core.database import Base
from punch_clock.modules.users.infrastructure.user_eraser import SqlAlchemyUserEraser
from tests.fakes import FixedClock

PERSONAL_COLUMN = re.compile(
    r"(name|email|phone|note|reason|registration_number|latitude|longitude|accuracy|params|details)"
)

NOT_PERSONAL = {
    "holidays.name": "the name of a public or company holiday, not of a person",
    "roles.name": "the name of a role such as Admin or Employee",
    "user_roles.role_name": "the role granted to the user, kept as organizational data",
    "work_sites.name": "the name of a company site",
    "work_sites.name_normalized": "the normalized name of a company site",
    "work_sites.latitude": "the position of a company site, not of a person",
    "work_sites.longitude": "the position of a company site, not of a person",
}

READS_CURRENT_IDENTITY = {"auth_attempts", "notifications", "audit_logs"}


def erasers() -> list:
    session = cast(AsyncSession, None)
    return personal_data_erasers(session, FixedClock(datetime(2030, 1, 1, tzinfo=UTC)))


def erased_tables() -> set[str]:
    return {sys.modules[type(eraser).__module__].TABLE for eraser in erasers()}


def uncovered(tables: Iterable[Table], handled: set[str], exceptions: dict[str, str]) -> set[str]:
    return {
        f"{table.name}.{column.name}"
        for table in tables
        for column in table.columns
        if PERSONAL_COLUMN.search(column.name)
        and table.name not in handled
        and f"{table.name}.{column.name}" not in exceptions
    }


def test_every_personal_column_has_an_eraser_or_a_reason() -> None:
    assert uncovered(Base.metadata.sorted_tables, erased_tables(), NOT_PERSONAL) == set()


def test_every_exception_still_exists() -> None:
    columns = {
        f"{table.name}.{column.name}"
        for table in Base.metadata.sorted_tables
        for column in table.columns
    }

    assert set(NOT_PERSONAL) <= columns
    assert all(reason.strip() for reason in NOT_PERSONAL.values())


def test_a_new_table_with_an_email_and_no_eraser_fails() -> None:
    metadata = MetaData()
    table = Table(
        "visitor_badges",
        metadata,
        Column("id", Integer, primary_key=True),
        Column("visitor_email", String(254)),
    )

    assert uncovered([table], erased_tables(), NOT_PERSONAL) == {"visitor_badges.visitor_email"}


def test_the_user_table_is_erased_last() -> None:
    wired = erasers()
    tables = [sys.modules[type(eraser).__module__].TABLE for eraser in wired]

    assert isinstance(wired[-1], SqlAlchemyUserEraser)
    assert set(tables[:-1]) >= READS_CURRENT_IDENTITY
    assert len(tables) == len(set(tables))
