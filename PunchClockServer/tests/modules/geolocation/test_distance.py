import pytest

from punch_clock.modules.geolocation.domain.distance import haversine_meters
from punch_clock.modules.geolocation.domain.evaluator import round_coordinate


@pytest.mark.parametrize(
    ("points", "expected", "tolerance"),
    [
        ((-8.04761, -34.877, -8.04761, -34.877), 0, 0),
        ((0.0, 0.0, 0.001, 0.0), 111, 1),
        ((0.0, 0.0, 0.0, 1.0), 111_195, 200),
        ((0.0, 0.0, 0.0, 180.0), 20_015_087, 1000),
        ((10.0, 20.0, -10.0, -160.0), 20_015_087, 1000),
    ],
)
def test_haversine_known_distances(points, expected, tolerance) -> None:
    assert abs(haversine_meters(*points) - expected) <= tolerance


@pytest.mark.parametrize(
    "points",
    [(-8.04761, -34.877, -8.1, -34.9), (51.5, -0.12, 48.85, 2.35), (0.0, 179.9, 0.0, -179.9)],
)
def test_haversine_is_symmetric(points) -> None:
    lat1, lon1, lat2, lon2 = points

    assert haversine_meters(lat1, lon1, lat2, lon2) == pytest.approx(
        haversine_meters(lat2, lon2, lat1, lon1)
    )


@pytest.mark.parametrize(
    ("value", "expected"),
    [(-8.047612345, -8.04761), (-34.877004999, -34.877), (12.345678, 12.34568), (0.0, 0.0)],
)
def test_round_coordinate_keeps_five_decimals(value, expected) -> None:
    assert round_coordinate(value) == expected
