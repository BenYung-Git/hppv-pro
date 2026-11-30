"""Soccer predicted HAD odds helpers."""

from __future__ import annotations

from hppv.odds_format import compute_odds_diff, format_odds_number
from hppv.soccer_prediction import odds_from_probability, poisson_had_probabilities
from hppv.soccer_prediction_settings import FORM_LIMIT, MIN_FORM_MATCHES


def test_form_limit_tracks_horse_half() -> None:
    assert FORM_LIMIT == 12
    assert MIN_FORM_MATCHES == FORM_LIMIT // 2
    assert MIN_FORM_MATCHES == 6


def test_poisson_probabilities_sum_near_one() -> None:
    p_h, p_d, p_a = poisson_had_probabilities(1.3, 1.1)
    total = p_h + p_d + p_a
    assert 0.99 <= total <= 1.0


def test_odds_from_probability_formats() -> None:
    assert odds_from_probability(0.5) == 2.0
    assert odds_from_probability(0) is None
    assert format_odds_number(2.50) == "2.5"


def test_shared_odds_diff() -> None:
    assert compute_odds_diff(2.5, 2.0) == "0.5"
    assert compute_odds_diff(None, 2.0) is None
