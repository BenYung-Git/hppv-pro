"""Shared odds parse / format / diff helpers (racing + soccer)."""

from __future__ import annotations

from typing import Any


def parse_odds_number(raw: Any) -> float | None:
    """Parse stored/GraphQL odds text to float. Missing/invalid → None (no invent)."""
    if raw is None:
        return None
    if isinstance(raw, bool):
        return None
    if isinstance(raw, (int, float)):
        return float(raw)
    text = str(raw).strip()
    if not text:
        return None
    try:
        return float(text)
    except ValueError:
        return None


def format_odds_number(odds_decimal: float) -> str:
    """Same display convention as predicted odds: up to 2 decimals, trim zeros."""
    v = round(float(odds_decimal), 2)
    s = f"{v:.2f}"
    if "." in s:
        s = s.rstrip("0").rstrip(".")
    return s


def compute_odds_diff(predicted_odds: Any, immediate_odds: Any) -> str | None:
    """預測賠率 − 即時賠率. Either side missing/invalid → None (store NULL)."""
    predicted = parse_odds_number(predicted_odds)
    immediate = parse_odds_number(immediate_odds)
    if predicted is None or immediate is None:
        return None
    return format_odds_number(predicted - immediate)
