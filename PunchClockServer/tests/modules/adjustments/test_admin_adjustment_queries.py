from datetime import timedelta
from uuid import uuid4

import pytest

from punch_clock.modules.adjustments.application.queries.get_adjustment_detail_query import (
    GetAdjustmentDetailQuery,
)
from punch_clock.modules.adjustments.application.queries.get_pending_count_query import (
    GetPendingCountQuery,
)
from punch_clock.modules.adjustments.application.queries.list_all_adjustments_query import (
    ListAllAdjustmentsQuery,
)
from punch_clock.modules.adjustments.application.requests.list_all_adjustments_params import (
    ListAllAdjustmentsParams,
)
from punch_clock.modules.adjustments.domain.adjustment_status import AdjustmentStatus
from punch_clock.modules.adjustments.domain.exceptions import AdjustmentNotFoundError
from punch_clock.modules.punches.domain.punch_type import PunchType
from tests.fakes import admin_actor
from tests.modules.adjustments.decision_helpers import (
    ADMIN,
    ANA,
    BRUNO,
    DecisionScenario,
    add_exit,
    change_of,
    partial_day,
)
from tests.modules.adjustments.helpers import DAY, NOW, at
from tests.modules.timesheets.helpers import local_punch


def listing(
    status: AdjustmentStatus | None = None,
    search: str | None = None,
    page: int = 1,
    page_size: int = 10,
) -> ListAllAdjustmentsQuery:
    return ListAllAdjustmentsQuery(
        status=status, search=search, page=page, page_size=page_size, actor=admin_actor()
    )


async def test_detail_of_applicable_pending_has_before_and_after() -> None:
    request = add_exit()
    scenario = DecisionScenario(partial_day(), [request])

    detail = await scenario.detail_handler().handle(
        GetAdjustmentDetailQuery(request.id, actor=admin_actor())
    )

    assert detail.is_applicable is True
    assert detail.invalid_reason is None
    assert [punch.type for punch in detail.day_before or []] == [
        PunchType.ENTRY,
        PunchType.LUNCH_START,
        PunchType.LUNCH_END,
    ]
    assert [punch.type for punch in detail.day_after or []] == [
        PunchType.ENTRY,
        PunchType.LUNCH_START,
        PunchType.LUNCH_END,
        PunchType.EXIT,
    ]
    assert (detail.day_after or [])[-1].punched_at == at(17)
    assert detail.employee.full_name == ANA.full_name


async def test_detail_of_invalid_pending_has_reason_and_no_after() -> None:
    request = add_exit()
    day = [*partial_day(), local_punch(ANA.id, DAY, PunchType.EXIT, 18)]
    scenario = DecisionScenario(day, [request])

    detail = await scenario.detail_handler().handle(
        GetAdjustmentDetailQuery(request.id, actor=admin_actor())
    )

    assert detail.is_applicable is False
    assert detail.day_after is None
    assert len(detail.day_before or []) == 4
    assert detail.invalid_reason == "The punch 'Exit' can only be registered once per day."


async def test_detail_of_decided_request_has_no_days() -> None:
    request = add_exit().reject(ADMIN.id, NOW, "Sem comprovação")
    scenario = DecisionScenario(partial_day(), [request])

    detail = await scenario.detail_handler().handle(
        GetAdjustmentDetailQuery(request.id, actor=admin_actor())
    )

    assert detail.day_before is None
    assert detail.day_after is None
    assert detail.is_applicable is False
    assert detail.decided_by_name == ADMIN.full_name
    assert detail.decision_note == "Sem comprovação"


async def test_detail_of_unknown_is_not_found() -> None:
    with pytest.raises(AdjustmentNotFoundError):
        await (
            DecisionScenario()
            .detail_handler()
            .handle(GetAdjustmentDetailQuery(uuid4(), actor=admin_actor()))
        )


def build_queue() -> tuple[DecisionScenario, dict[str, object]]:
    day = partial_day()
    old_pending = add_exit(created_at=NOW - timedelta(days=3))
    new_pending = change_of(day[0], 8, 5)
    bruno_pending = add_exit(user_id=BRUNO.id, created_at=NOW - timedelta(days=1))
    old_rejected = add_exit(created_at=NOW - timedelta(days=5)).reject(
        ADMIN.id, NOW - timedelta(days=4), "Sem comprovação"
    )
    new_approved = add_exit(created_at=NOW - timedelta(days=2)).approve(ADMIN.id, NOW, None)
    requests = [old_pending, new_pending, bruno_pending, old_rejected, new_approved]
    scenario = DecisionScenario(day, requests)
    return scenario, {
        "old_pending": old_pending.id,
        "new_pending": new_pending.id,
        "bruno_pending": bruno_pending.id,
        "old_rejected": old_rejected.id,
        "new_approved": new_approved.id,
    }


async def test_list_orders_pending_first_oldest_then_others_newest() -> None:
    scenario, ids = build_queue()

    page = await scenario.list_handler().handle(listing())

    assert [item.id for item in page.items] == [
        ids["old_pending"],
        ids["bruno_pending"],
        ids["new_pending"],
        ids["new_approved"],
        ids["old_rejected"],
    ]
    assert page.total_items == 5
    assert page.total_pages == 1


async def test_list_filters_by_status() -> None:
    scenario, ids = build_queue()

    page = await scenario.list_handler().handle(listing(status=AdjustmentStatus.REJECTED))

    assert [item.id for item in page.items] == [ids["old_rejected"]]
    assert page.items[0].decided_by_name == ADMIN.full_name


@pytest.mark.parametrize("search", ["BRUNO", "lima", "bruno_100%", "100%@"])
async def test_list_searches_by_name_or_email(search: str) -> None:
    scenario, ids = build_queue()

    page = await scenario.list_handler().handle(listing(search=search))

    assert [item.id for item in page.items] == [ids["bruno_pending"]]
    assert page.items[0].employee.email == BRUNO.email


async def test_list_search_treats_percent_as_text() -> None:
    scenario, _ = build_queue()

    page = await scenario.list_handler().handle(listing(search="%"))

    assert {item.employee.id for item in page.items} == {BRUNO.id}


async def test_list_paginates() -> None:
    scenario, ids = build_queue()

    first = await scenario.list_handler().handle(listing(page=1, page_size=2))
    third = await scenario.list_handler().handle(listing(page=3, page_size=2))

    assert [item.id for item in first.items] == [ids["old_pending"], ids["bruno_pending"]]
    assert [item.id for item in third.items] == [ids["old_rejected"]]
    assert first.total_pages == 3
    assert third.total_items == 5


async def test_list_resolves_users_and_punches_in_one_batch_each() -> None:
    scenario, _ = build_queue()

    page = await scenario.list_handler().handle(listing())

    assert len(scenario.users.id_queries) == 1
    assert scenario.users.id_queries[0] == {ANA.id, BRUNO.id, ADMIN.id}
    assert len(scenario.punches.id_queries) == 1
    assert {item.employee.full_name for item in page.items} == {ANA.full_name, BRUNO.full_name}


async def test_pending_count() -> None:
    scenario, _ = build_queue()

    result = await scenario.count_handler().handle(GetPendingCountQuery(actor=admin_actor()))

    assert result.count == 3


def test_list_params_normalize_search() -> None:
    params = ListAllAdjustmentsParams.model_validate({"search": "   ", "pageSize": 20})

    assert params.search is None
    assert params.page_size == 20
