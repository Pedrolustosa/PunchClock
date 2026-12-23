from punch_clock.modules.punches.domain.punch_type import PunchType

NEXT_PUNCH_TYPES: dict[PunchType | None, tuple[PunchType, ...]] = {
    None: (PunchType.ENTRY,),
    PunchType.ENTRY: (PunchType.LUNCH_START, PunchType.EXIT),
    PunchType.LUNCH_START: (PunchType.LUNCH_END,),
    PunchType.LUNCH_END: (PunchType.EXIT,),
    PunchType.EXIT: (),
}


def allowed_punch_types(last: PunchType | None) -> tuple[PunchType, ...]:
    return NEXT_PUNCH_TYPES[last]
