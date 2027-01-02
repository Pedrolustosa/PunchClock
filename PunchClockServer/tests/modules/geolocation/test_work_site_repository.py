from dataclasses import replace
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError

from punch_clock.modules.geolocation.infrastructure.work_site_repository import (
    SqlAlchemyWorkSiteRepository,
)
from tests.modules.geolocation.helpers import make_site
from tests.sql_database import sql_session


async def test_add_get_update_and_delete() -> None:
    async with sql_session() as session:
        repository = SqlAlchemyWorkSiteRepository(session)
        site = make_site("Matriz")
        await repository.add(site)

        assert await repository.get(site.id) == site
        assert await repository.get(uuid4()) is None

        moved = replace(
            site,
            name="Filial Norte",
            latitude=-8.0,
            longitude=-34.9,
            radius_meters=250,
            is_active=False,
        )
        await repository.update(moved)
        await repository.update(replace(moved, id=uuid4()))

        assert await repository.get(site.id) == moved
        assert await repository.count() == 1

        await repository.delete(moved)
        assert await repository.get(site.id) is None
        assert await repository.count() == 0


async def test_lists_are_ordered_by_name_and_active_only() -> None:
    async with sql_session() as session:
        repository = SqlAlchemyWorkSiteRepository(session)
        centro = make_site("Centro")
        matriz = make_site("Matriz")
        antiga = make_site("Antiga", active=False)
        for site in (matriz, antiga, centro):
            await repository.add(site)

        assert [site.name for site in await repository.list_all()] == ["Antiga", "Centro", "Matriz"]
        assert {site.id for site in await repository.list_active()} == {centro.id, matriz.id}
        assert await repository.count() == 3
        assert await repository.count_active() == 2


async def test_empty_table_counts_zero() -> None:
    async with sql_session() as session:
        repository = SqlAlchemyWorkSiteRepository(session)

        assert await repository.list_all() == []
        assert await repository.list_active() == []
        assert await repository.count() == 0
        assert await repository.count_active() == 0


async def test_exists_name_uses_the_normalized_name_and_can_skip_one_site() -> None:
    async with sql_session() as session:
        repository = SqlAlchemyWorkSiteRepository(session)
        site = make_site("Matriz Recife")
        await repository.add(site)

        assert await repository.exists_name(site.name_normalized)
        assert not await repository.exists_name(site.name_normalized, except_id=site.id)
        assert await repository.exists_name(site.name_normalized, except_id=uuid4())
        assert not await repository.exists_name(make_site("Outra").name_normalized)


async def test_the_database_refuses_two_sites_with_the_same_normalized_name() -> None:
    async with sql_session() as session:
        repository = SqlAlchemyWorkSiteRepository(session)
        await repository.add(make_site("Matriz"))

        with pytest.raises(IntegrityError):
            await repository.add(make_site(" MATRIZ "))
