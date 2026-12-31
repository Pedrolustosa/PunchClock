from punch_clock.modules.auth.application.queries.get_registration_status_query import (
    GetRegistrationStatusQuery,
)
from punch_clock.modules.auth.application.responses.registration_status_response import (
    RegistrationStatusResponse,
)


class GetRegistrationStatusHandler:
    def __init__(self, enabled: bool) -> None:
        self._enabled = enabled

    async def handle(self, query: GetRegistrationStatusQuery) -> RegistrationStatusResponse:
        return RegistrationStatusResponse(enabled=self._enabled)
