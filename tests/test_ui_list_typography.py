"""Shared list typography: exactly two persisted fields."""

from __future__ import annotations

from pathlib import Path

import pytest

from hppv import ui_list_typography as typo


def test_seed_and_roundtrip(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    path = tmp_path / "ui_list_typography.json"
    monkeypatch.setattr(typo, "ui_list_typography_path", lambda: path)

    assert not path.is_file()
    seeded = typo.require_ui_list_typography()
    assert seeded == {
        "list_font_family": typo.LIST_FONT_FAMILY_DEFAULT,
        "list_font_size": typo.LIST_FONT_SIZE_DEFAULT,
    }
    assert path.is_file()
    assert set(seeded.keys()) == {"list_font_family", "list_font_size"}

    georgia = next(
        o["value"] for o in typo.LIST_FONT_FAMILY_OPTIONS if "georgia" in o["label_key"]
    )
    saved = typo.save_ui_list_typography(
        {"list_font_family": georgia, "list_font_size": "14px", "extra": 1}
    )
    assert saved == {
        "list_font_family": georgia,
        "list_font_size": "14px",
    }
    assert typo.require_ui_list_typography() == saved


def test_reject_empty(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    monkeypatch.setattr(typo, "ui_list_typography_path", lambda: tmp_path / "t.json")
    with pytest.raises(typo.UiListTypographyError):
        typo.save_ui_list_typography({"list_font_family": "", "list_font_size": "13px"})
