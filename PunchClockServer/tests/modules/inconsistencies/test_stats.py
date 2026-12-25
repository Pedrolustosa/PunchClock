import pytest

from punch_clock.modules.inconsistencies.domain.stats import median, median_absolute_deviation


def test_median_of_odd_count() -> None:
    assert median([5, 1, 3]) == 3


def test_median_of_even_count() -> None:
    assert median([4, 1, 3, 2]) == 2.5


def test_mad_of_constant_series_is_zero() -> None:
    assert median_absolute_deviation([480, 480, 480, 480]) == 0


def test_mad_of_known_series() -> None:
    assert median_absolute_deviation([1, 1, 2, 2, 4, 6, 9]) == 1


def test_median_requires_values() -> None:
    with pytest.raises(ValueError):
        median([])
