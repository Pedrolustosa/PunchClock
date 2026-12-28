from collections.abc import Iterable

from punch_clock.modules.geolocation.domain.distance import haversine_meters
from punch_clock.modules.geolocation.domain.work_site import WorkSite
from punch_clock.shared.geolocation import LocationInput, LocationOutcome, LocationStatus

MAX_ACCURACY_METERS = 100
COORDINATE_DECIMALS = 5


def round_coordinate(value: float) -> float:
    return round(value, COORDINATE_DECIMALS)


def evaluate_location(
    location: LocationInput,
    sites: Iterable[WorkSite],
    max_accuracy: float = MAX_ACCURACY_METERS,
) -> LocationOutcome:
    accuracy = round(location.accuracy_meters)
    base = {
        "accuracy_meters": accuracy,
        "latitude": location.latitude,
        "longitude": location.longitude,
    }
    if location.accuracy_meters > max_accuracy:
        return LocationOutcome(status=LocationStatus.LOW_ACCURACY, **base)
    candidates = [
        (
            round(
                haversine_meters(
                    location.latitude, location.longitude, site.latitude, site.longitude
                )
            ),
            site,
        )
        for site in sites
        if site.is_active
    ]
    if not candidates:
        return LocationOutcome(status=LocationStatus.OUTSIDE, **base)
    distance, site = min(
        candidates,
        key=lambda pair: (pair[0] - pair[1].radius_meters, pair[1].name.casefold()),
    )
    status = LocationStatus.INSIDE if distance <= site.radius_meters else LocationStatus.OUTSIDE
    return LocationOutcome(
        status=status,
        site_id=site.id,
        site_name=site.name,
        distance_meters=distance,
        **base,
    )
