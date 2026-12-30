from punch_clock.modules.geolocation.domain.distance import haversine_meters
from punch_clock.modules.geolocation.domain.evaluator import evaluate_location
from punch_clock.shared.geolocation import LocationInput, LocationStatus
from tests.modules.geolocation.helpers import MATRIZ_LAT, MATRIZ_LON, make_site, north_of


def test_inside_returns_site_and_distance() -> None:
    site = make_site()

    outcome = evaluate_location(north_of(30), [site])

    assert outcome.status == LocationStatus.INSIDE
    assert (outcome.site_id, outcome.site_name) == (site.id, "Matriz")
    assert outcome.distance_meters == 30
    assert outcome.accuracy_meters == 10


def test_exactly_on_the_radius_is_inside_and_one_meter_more_is_outside() -> None:
    location = north_of(250)
    distance = round(
        haversine_meters(location.latitude, location.longitude, MATRIZ_LAT, MATRIZ_LON)
    )

    on_edge = evaluate_location(location, [make_site(radius=distance)])
    beyond = evaluate_location(location, [make_site(radius=distance - 1)])

    assert (on_edge.status, on_edge.distance_meters) == (LocationStatus.INSIDE, distance)
    assert beyond.status == LocationStatus.OUTSIDE
    assert beyond.site_name == "Matriz"
    assert beyond.distance_meters == distance


def test_accuracy_above_100_is_low_even_at_the_center() -> None:
    center = LocationInput(MATRIZ_LAT, MATRIZ_LON, accuracy_meters=100.5)

    outcome = evaluate_location(center, [make_site()])

    assert outcome.status == LocationStatus.LOW_ACCURACY
    assert outcome.site_id is None


def test_accuracy_of_100_is_not_low() -> None:
    center = LocationInput(MATRIZ_LAT, MATRIZ_LON, accuracy_meters=100)

    assert evaluate_location(center, [make_site()]).status == LocationStatus.INSIDE


def test_picks_the_smallest_distance_minus_radius() -> None:
    near_small = make_site("Perto", radius=20)
    far_large = make_site("Longe", latitude=MATRIZ_LAT + 900 / 111_195, radius=1000)

    outcome = evaluate_location(north_of(60), [near_small, far_large])

    assert outcome.site_name == "Longe"
    assert outcome.status == LocationStatus.INSIDE


def test_tie_is_broken_by_name() -> None:
    sites = [make_site("Bravo"), make_site("alfa")]

    assert evaluate_location(north_of(10), sites).site_name == "alfa"


def test_inactive_sites_are_ignored() -> None:
    sites = [make_site("Inativa", active=False), make_site("Filial", latitude=-8.1, radius=50)]

    outcome = evaluate_location(north_of(0), sites)

    assert outcome.site_name == "Filial"
    assert outcome.status == LocationStatus.OUTSIDE


def test_without_active_sites_is_outside_without_site() -> None:
    outcome = evaluate_location(north_of(0), [make_site(active=False)])

    assert outcome.status == LocationStatus.OUTSIDE
    assert (outcome.site_id, outcome.site_name, outcome.distance_meters) == (None, None, None)
