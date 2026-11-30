"""Soccer predicted HAD odds (independent Poisson) and odds-diff writers."""

from __future__ import annotations

import logging
import math
import sqlite3
from dataclasses import dataclass
from typing import Any

from hppv.odds_format import compute_odds_diff, format_odds_number
from hppv.schema import SOCCER_DAILY_TABLE
from hppv.soccer_match_form import (
    MatchFormAnchor,
    MatchFormValidationError,
    TeamUnresolvedError,
    fetch_team_recent,
    is_stat_eligible,
    resolve_anchor_from_daily_match_id,
)
from hppv.soccer_prediction_settings import (
    FORM_LIMIT,
    MIN_FORM_MATCHES,
    POISSON_MAX_GOALS,
)

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class PredictedHadOdds:
    home: float
    draw: float
    away: float


def _team_gf_ga(rows: list[Any], *, subject_team_id: str) -> tuple[list[int], list[int]]:
    gf_list: list[int] = []
    ga_list: list[int] = []
    for row in rows:
        if not is_stat_eligible(row):
            continue
        try:
            home_g = int(row["score_ft_home"])
            away_g = int(row["score_ft_away"])
        except (TypeError, ValueError):
            continue
        home_id = str(row["home_team_id"] or "").strip()
        away_id = str(row["away_team_id"] or "").strip()
        if subject_team_id == home_id:
            gf_list.append(home_g)
            ga_list.append(away_g)
        elif subject_team_id == away_id:
            gf_list.append(away_g)
            ga_list.append(home_g)
    return gf_list, ga_list


def _mean(values: list[int]) -> float | None:
    if not values:
        return None
    return sum(values) / float(len(values))


def _poisson_pmf(k: int, lam: float) -> float:
    if lam < 0:
        return 0.0
    if lam == 0.0:
        return 1.0 if k == 0 else 0.0
    return math.exp(-lam) * (lam**k) / math.factorial(k)


def poisson_had_probabilities(
    lambda_home: float,
    lambda_away: float,
    *,
    max_goals: int = POISSON_MAX_GOALS,
) -> tuple[float, float, float]:
    """Independent Poisson score matrix → (P_home, P_draw, P_away)."""
    p_home = p_draw = p_away = 0.0
    for h in range(0, max_goals + 1):
        ph = _poisson_pmf(h, lambda_home)
        for a in range(0, max_goals + 1):
            p = ph * _poisson_pmf(a, lambda_away)
            if h > a:
                p_home += p
            elif h < a:
                p_away += p
            else:
                p_draw += p
    return p_home, p_draw, p_away


def odds_from_probability(prob: float) -> float | None:
    if prob is None or prob <= 0.0:
        return None
    return float(format_odds_number(1.0 / prob))


def compute_predicted_had_odds(
    conn: sqlite3.Connection,
    anchor: MatchFormAnchor,
    *,
    form_limit: int = FORM_LIMIT,
    min_matches: int = MIN_FORM_MATCHES,
    max_goals: int = POISSON_MAX_GOALS,
) -> PredictedHadOdds | None:
    """
    Home: last N home games GF/GA; Away: last N away games GF/GA.
    λ_home = (home_gf_avg + away_ga_avg) / 2
    λ_away = (away_gf_avg + home_ga_avg) / 2
    Either side below min_matches → None (caller stores NULL for all three).
    """
    home_rows = fetch_team_recent(
        conn,
        anchor,
        subject_team_id=anchor.home.team_id,
        limit=form_limit,
        venue="home",
        competition="all",
    )
    away_rows = fetch_team_recent(
        conn,
        anchor,
        subject_team_id=anchor.away.team_id,
        limit=form_limit,
        venue="away",
        competition="all",
    )
    home_gf, home_ga = _team_gf_ga(home_rows, subject_team_id=anchor.home.team_id)
    away_gf, away_ga = _team_gf_ga(away_rows, subject_team_id=anchor.away.team_id)
    if len(home_gf) < min_matches or len(away_gf) < min_matches:
        return None
    home_gf_avg = _mean(home_gf)
    home_ga_avg = _mean(home_ga)
    away_gf_avg = _mean(away_gf)
    away_ga_avg = _mean(away_ga)
    if (
        home_gf_avg is None
        or home_ga_avg is None
        or away_gf_avg is None
        or away_ga_avg is None
    ):
        return None
    lambda_home = (home_gf_avg + away_ga_avg) / 2.0
    lambda_away = (away_gf_avg + home_ga_avg) / 2.0
    p_home, p_draw, p_away = poisson_had_probabilities(
        lambda_home, lambda_away, max_goals=max_goals
    )
    o_home = odds_from_probability(p_home)
    o_draw = odds_from_probability(p_draw)
    o_away = odds_from_probability(p_away)
    if o_home is None or o_draw is None or o_away is None:
        return None
    return PredictedHadOdds(home=o_home, draw=o_draw, away=o_away)


def _daily_finished(row: Any) -> bool:
    """Stop refreshing pred/diff once final_result is written (FT or void)."""
    keys = set(row.keys()) if hasattr(row, "keys") else set()
    if "final_result" not in keys:
        return False
    val = row["final_result"]
    return val is not None and str(val).strip() != ""


def update_soccer_odds_diffs_for_row(
    conn: sqlite3.Connection,
    *,
    match_id: str,
    pred_home: Any,
    pred_draw: Any,
    pred_away: Any,
    home_odds: Any,
    draw_odds: Any,
    away_odds: Any,
) -> None:
    """Thin soccer writer: shared compute_odds_diff → three diff columns."""
    conn.execute(
        f"""
        UPDATE {SOCCER_DAILY_TABLE} SET
            home_odds_diff = ?,
            draw_odds_diff = ?,
            away_odds_diff = ?
        WHERE match_id = ?;
        """,
        (
            compute_odds_diff(pred_home, home_odds),
            compute_odds_diff(pred_draw, draw_odds),
            compute_odds_diff(pred_away, away_odds),
            match_id,
        ),
    )


def apply_predicted_odds_for_match(
    conn: sqlite3.Connection,
    match_id: str,
) -> str:
    """
    Compute and write pred_*_odds + *_odds_diff for one soccer_daily row.
    Returns: updated | skipped_finished | skipped_unresolved | null_insufficient
    """
    row = conn.execute(
        f"""
        SELECT match_id, home_team, away_team, kickoff_at,
               home_odds, draw_odds, away_odds, final_result
          FROM {SOCCER_DAILY_TABLE}
         WHERE match_id = ?
         LIMIT 1;
        """,
        (match_id,),
    ).fetchone()
    if row is None:
        return "missing"
    if _daily_finished(row):
        return "skipped_finished"
    try:
        anchor = resolve_anchor_from_daily_match_id(conn, match_id)
    except (MatchFormValidationError, TeamUnresolvedError) as e:
        logger.info(
            "soccer predicted odds unresolved match_id=%s reason=%s",
            match_id,
            e,
        )
        conn.execute(
            f"""
            UPDATE {SOCCER_DAILY_TABLE} SET
                pred_home_odds = NULL,
                pred_draw_odds = NULL,
                pred_away_odds = NULL,
                home_odds_diff = NULL,
                draw_odds_diff = NULL,
                away_odds_diff = NULL
            WHERE match_id = ?;
            """,
            (match_id,),
        )
        return "skipped_unresolved"

    predicted = compute_predicted_had_odds(conn, anchor)
    if predicted is None:
        conn.execute(
            f"""
            UPDATE {SOCCER_DAILY_TABLE} SET
                pred_home_odds = NULL,
                pred_draw_odds = NULL,
                pred_away_odds = NULL,
                home_odds_diff = NULL,
                draw_odds_diff = NULL,
                away_odds_diff = NULL
            WHERE match_id = ?;
            """,
            (match_id,),
        )
        return "null_insufficient"

    conn.execute(
        f"""
        UPDATE {SOCCER_DAILY_TABLE} SET
            pred_home_odds = ?,
            pred_draw_odds = ?,
            pred_away_odds = ?
        WHERE match_id = ?;
        """,
        (predicted.home, predicted.draw, predicted.away, match_id),
    )
    update_soccer_odds_diffs_for_row(
        conn,
        match_id=match_id,
        pred_home=predicted.home,
        pred_draw=predicted.draw,
        pred_away=predicted.away,
        home_odds=row["home_odds"],
        draw_odds=row["draw_odds"],
        away_odds=row["away_odds"],
    )
    return "updated"


def refresh_odds_diffs_for_match(conn: sqlite3.Connection, match_id: str) -> str:
    """Recompute *_odds_diff from stored pred + live odds. Skip if finished."""
    row = conn.execute(
        f"""
        SELECT pred_home_odds, pred_draw_odds, pred_away_odds,
               home_odds, draw_odds, away_odds, final_result
          FROM {SOCCER_DAILY_TABLE}
         WHERE match_id = ?
         LIMIT 1;
        """,
        (match_id,),
    ).fetchone()
    if row is None:
        return "missing"
    if _daily_finished(row):
        return "skipped_finished"
    update_soccer_odds_diffs_for_row(
        conn,
        match_id=match_id,
        pred_home=row["pred_home_odds"],
        pred_draw=row["pred_draw_odds"],
        pred_away=row["pred_away_odds"],
        home_odds=row["home_odds"],
        draw_odds=row["draw_odds"],
        away_odds=row["away_odds"],
    )
    return "updated"


def refresh_predictions_for_match_ids(
    conn: sqlite3.Connection,
    match_ids: list[str] | tuple[str, ...] | set[str],
) -> dict[str, int]:
    counts = {
        "updated": 0,
        "skipped_finished": 0,
        "skipped_unresolved": 0,
        "null_insufficient": 0,
        "missing": 0,
    }
    for mid in match_ids:
        code = apply_predicted_odds_for_match(conn, str(mid))
        counts[code] = counts.get(code, 0) + 1
    return counts


def refresh_diffs_for_match_ids(
    conn: sqlite3.Connection,
    match_ids: list[str] | tuple[str, ...] | set[str],
) -> dict[str, int]:
    counts = {"updated": 0, "skipped_finished": 0, "missing": 0}
    for mid in match_ids:
        code = refresh_odds_diffs_for_match(conn, str(mid))
        counts[code] = counts.get(code, 0) + 1
    return counts
