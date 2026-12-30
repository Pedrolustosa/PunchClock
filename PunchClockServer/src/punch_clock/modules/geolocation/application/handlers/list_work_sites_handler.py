from punch_clock.modules.geolocation.application.dtos.work_site_dto import WorkSiteDto
from punch_clock.modules.geolocation.application.mappers import to_work_site_dto
from punch_clock.modules.geolocation.application.ports.work_site_repository import (
    WorkSiteRepository,
)
from punch_clock.modules.geolocation.application.queries.list_work_sites_query import (
    ListWorkSitesQuery,
)


class ListWorkSitesHandler:
    def __init__(self, sites: WorkSiteRepository) -> None:
        self._sites = sites

    async def handle(self, query: ListWorkSitesQuery) -> list[WorkSiteDto]:
        sites = await self._sites.list_all()
        return [to_work_site_dto(site) for site in sorted(sites, key=lambda s: s.name.casefold())]
