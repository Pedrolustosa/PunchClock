from dataclasses import dataclass, field

from punch_clock.shared.team_access import Actor


@dataclass(frozen=True, slots=True)
class GetTeamTodayQuery:
    department: str | None = None
    actor: Actor = field(kw_only=True)
