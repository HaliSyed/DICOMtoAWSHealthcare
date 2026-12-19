from datetime import date

import pytest

from dicom_midi_ml import labels


def test_three_conditions_for_a_37_year_old():
    out = labels.labels(date(1980, 3, 10), date(2017, 6, 1))
    assert out == {"exact": 37.0, "basic": 35.0, "utility": 37.0}


def test_birthday_not_yet_reached_rounds_down():
    out = labels.labels(date(1980, 7, 1), date(2017, 6, 30))
    assert out["exact"] == 36.0 and out["utility"] == 36.0 and out["basic"] == 35.0


def test_utility_label_is_capped_at_90_like_the_pipeline():
    out = labels.labels(date(1920, 1, 1), date(2020, 6, 1))
    assert out["utility"] == 90.0 and out["basic"] == 90.0


def test_band_midpoint_rules():
    assert labels.band_midpoint("20-29") == 25.0
    assert labels.band_midpoint("90+") == 90.0
    with pytest.raises(ValueError):
        labels.band_midpoint("unknown")


def test_age_string_units():
    assert labels.utility_years("039Y") == 39.0
    assert labels.utility_years("006M") == 0.5
