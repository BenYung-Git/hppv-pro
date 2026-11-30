"""Soccer predicted-odds sampling settings.

FORM_LIMIT imports the shared racing HORSE_FORM_LIMIT (kept in racing_horse_form).
MIN_FORM_MATCHES tracks half of FORM_LIMIT — never hardcode a fixed 6.
"""

from __future__ import annotations

from hppv.racing_horse_form import HORSE_FORM_LIMIT

# Recent completed matches per team used for λ (home venue / away venue).
FORM_LIMIT: int = HORSE_FORM_LIMIT

# Either side below this → all three pred_*_odds are NULL.
MIN_FORM_MATCHES: int = FORM_LIMIT // 2

# Independent Poisson score-matrix truncation (0..N inclusive).
POISSON_MAX_GOALS: int = 10
