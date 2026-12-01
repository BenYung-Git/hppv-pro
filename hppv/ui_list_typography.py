"""Cross-sport shared list typography (2 fields; file-backed)."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from hppv.config import default_config

LIST_FONT_FAMILY_DEFAULT = '"Microsoft JhengHei", Arial, sans-serif'
LIST_FONT_SIZE_DEFAULT = "13px"

# Droplist catalogs (value stored as-is in JSON).
LIST_FONT_FAMILY_OPTIONS: tuple[dict[str, str], ...] = (
    {
        "value": '"Microsoft JhengHei", Arial, sans-serif',
        "label_key": "ui.list_typography.font.jhenghei",
    },
    {
        "value": '"Microsoft YaHei", Arial, sans-serif',
        "label_key": "ui.list_typography.font.yahei",
    },
    {
        "value": '"Noto Sans TC", "Microsoft JhengHei", sans-serif',
        "label_key": "ui.list_typography.font.noto_sans_tc",
    },
    {
        "value": "Arial, Helvetica, sans-serif",
        "label_key": "ui.list_typography.font.arial",
    },
    {
        "value": "Georgia, 'Times New Roman', serif",
        "label_key": "ui.list_typography.font.georgia",
    },
    {
        "value": "Consolas, 'Courier New', monospace",
        "label_key": "ui.list_typography.font.consolas",
    },
)

LIST_FONT_SIZE_OPTIONS: tuple[dict[str, str], ...] = (
    {"value": "9px", "label_key": "ui.list_typography.size.9"},
    {"value": "10px", "label_key": "ui.list_typography.size.10"},
    {"value": "12px", "label_key": "ui.list_typography.size.12"},
    {"value": "13px", "label_key": "ui.list_typography.size.13"},
    {"value": "14px", "label_key": "ui.list_typography.size.14"},
    {"value": "15px", "label_key": "ui.list_typography.size.15"},
    {"value": "16px", "label_key": "ui.list_typography.size.16"},
    {"value": "18px", "label_key": "ui.list_typography.size.18"},
)

_ALLOWED_KEYS = frozenset({"list_font_family", "list_font_size"})
_FAMILY_VALUES = frozenset(o["value"] for o in LIST_FONT_FAMILY_OPTIONS)
_SIZE_VALUES = frozenset(o["value"] for o in LIST_FONT_SIZE_OPTIONS)


class UiListTypographyError(Exception):
    def __init__(self, code: str, detail: str = "") -> None:
        self.code = code
        self.detail = detail
        super().__init__(code if not detail else f"{code}: {detail}")


def ui_list_typography_path() -> Path:
    return Path(default_config().data_dir) / "ui_list_typography.json"


def default_ui_list_typography() -> dict[str, str]:
    return {
        "list_font_family": LIST_FONT_FAMILY_DEFAULT,
        "list_font_size": LIST_FONT_SIZE_DEFAULT,
    }


def list_font_family_options_public() -> list[dict[str, str]]:
    return [{"value": o["value"], "label_key": o["label_key"]} for o in LIST_FONT_FAMILY_OPTIONS]


def list_font_size_options_public() -> list[dict[str, str]]:
    return [{"value": o["value"], "label_key": o["label_key"]} for o in LIST_FONT_SIZE_OPTIONS]


def normalize_ui_list_typography(raw: Any) -> dict[str, str]:
    if not isinstance(raw, dict):
        raise UiListTypographyError("invalid_settings", "root must be object")
    family = str(raw.get("list_font_family") or "").strip()
    size = str(raw.get("list_font_size") or "").strip()
    if family not in _FAMILY_VALUES:
        raise UiListTypographyError(
            "invalid_settings", f"unknown list_font_family: {family!r}"
        )
    if size not in _SIZE_VALUES:
        raise UiListTypographyError(
            "invalid_settings", f"unknown list_font_size: {size!r}"
        )
    return {
        "list_font_family": family,
        "list_font_size": size,
    }


def _read_raw(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, UnicodeError, json.JSONDecodeError) as e:
        raise UiListTypographyError(
            "invalid_stored_settings", f"cannot read: {path}"
        ) from e
    if not isinstance(data, dict):
        raise UiListTypographyError("invalid_stored_settings", "root must be object")
    return data


def save_ui_list_typography(settings: dict[str, Any]) -> dict[str, str]:
    normalized = normalize_ui_list_typography(settings)
    path = ui_list_typography_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    payload = json.dumps(normalized, ensure_ascii=False, indent=2) + "\n"
    tmp.write_text(payload, encoding="utf-8")
    tmp.replace(path)
    return normalized


def require_ui_list_typography() -> dict[str, str]:
    """Load stored settings; seed / repair to catalog defaults if missing/invalid."""
    path = ui_list_typography_path()
    raw = _read_raw(path)
    if raw is None:
        return save_ui_list_typography(default_ui_list_typography())
    try:
        normalized = normalize_ui_list_typography(
            {
                "list_font_family": raw.get("list_font_family"),
                "list_font_size": raw.get("list_font_size"),
            }
        )
    except UiListTypographyError:
        return save_ui_list_typography(default_ui_list_typography())
    if set(raw.keys()) - _ALLOWED_KEYS:
        return save_ui_list_typography(normalized)
    return normalized


__all__ = [
    "LIST_FONT_FAMILY_DEFAULT",
    "LIST_FONT_FAMILY_OPTIONS",
    "LIST_FONT_SIZE_DEFAULT",
    "LIST_FONT_SIZE_OPTIONS",
    "UiListTypographyError",
    "default_ui_list_typography",
    "list_font_family_options_public",
    "list_font_size_options_public",
    "normalize_ui_list_typography",
    "require_ui_list_typography",
    "save_ui_list_typography",
    "ui_list_typography_path",
]
