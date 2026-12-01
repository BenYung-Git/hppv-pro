"""Live racing analysis: independent layout + default unstarted race."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

import pytest

from hppv.db import get_connection, init_db
from hppv.racing_daily import (
    RacingDailyRaceCard,
    fetch_racing_daily_race,
    pick_default_unstarted_race_no,
)
from hppv.racing_layout import (
    LAYOUT_KEY_RACING_LIVE_ANALYSIS,
    RACING_LIVE_ANALYSIS_COLUMN_CATALOG,
    default_layout_settings,
)
from hppv.soccer_db import init_soccer_db

HKT = ZoneInfo("Asia/Hong_Kong")


def _seed_meeting(db: Path, *, post_times: dict[int, str] | None = None) -> None:
    init_db(db)
    times = post_times or {1: "13:00", 2: "13:30", 3: "14:00"}
    with get_connection(db) as conn:
        for race_no, post_time in times.items():
            conn.execute(
                """
                INSERT INTO racecard_race_info (
                  race_date, racecourse, race_no, event_name, distance, race_class,
                  post_time, race_course_area, track_name, meeting_venue
                ) VALUES (?, 'ST', ?, ?, '1200米', '第三班', ?, '草地', 'C', '沙田')
                """,
                ("2026/11/08", race_no, f"測試賽{race_no}", post_time),
            )
            conn.execute(
                """
                INSERT INTO racecard_starters (
                  race_date, racecourse, race_no, "後備", horse_id, "馬號", "馬名",
                  "檔位", "騎師", "練馬師", "負磅", "評分", "馬匹體重", "配備", "預測賠率", "即時賠率"
                ) VALUES (
                  '2026/11/08', 'ST', ?, '否', ?, '1', ?,
                  '3', '騎師甲', '練馬師乙', '120', '60', '1100', 'B', '5.5', '6.0'
                )
                """,
                (race_no, f"HK_2024_L{race_no:02d}", f"即時馬{race_no}"),
            )
            # Reserve starter with same 馬號 — live analysis must hide it.
            conn.execute(
                """
                INSERT INTO racecard_starters (
                  race_date, racecourse, race_no, "後備", horse_id, "馬號", "馬名",
                  "檔位", "騎師", "練馬師", "負磅", "評分", "馬匹體重", "配備", "預測賠率", "即時賠率"
                ) VALUES (
                  '2026/11/08', 'ST', ?, '是', ?, '1', ?,
                  '', '—', '—', '', '', '', '', '', ''
                )
                """,
                (race_no, f"HK_2024_R{race_no:02d}", f"後備馬{race_no}"),
            )
        conn.execute(
            """
            INSERT INTO racecard_meta(key, value) VALUES
              ('last_source_race_date', '2026/11/08'),
              ('last_source_racecourse_code', 'ST')
            ON CONFLICT(key) DO UPDATE SET value=excluded.value
            """
        )
        conn.commit()


def test_live_catalog_mirrors_daily() -> None:
    assert RACING_LIVE_ANALYSIS_COLUMN_CATALOG
    settings = default_layout_settings(LAYOUT_KEY_RACING_LIVE_ANALYSIS)
    assert all(c["visible"] for c in settings["columns"])
    assert len(settings["columns"]) == len(RACING_LIVE_ANALYSIS_COLUMN_CATALOG)


def test_pick_default_unstarted_first_future() -> None:
    races = [
        RacingDailyRaceCard(race_no=1, horse_count=1, post_time="12:00"),
        RacingDailyRaceCard(race_no=2, horse_count=1, post_time="13:00"),
        RacingDailyRaceCard(race_no=3, horse_count=1, post_time="14:00"),
    ]
    now = datetime(2026, 11, 8, 12, 30, tzinfo=HKT)
    assert pick_default_unstarted_race_no(
        races, race_date="2026/11/08", now=now
    ) == 2


def test_pick_default_all_started_falls_back_first() -> None:
    races = [
        RacingDailyRaceCard(race_no=1, horse_count=1, post_time="12:00"),
        RacingDailyRaceCard(race_no=2, horse_count=1, post_time="12:30"),
    ]
    now = datetime(2026, 11, 8, 15, 0, tzinfo=HKT)
    assert pick_default_unstarted_race_no(
        races, race_date="2026/11/08", now=now
    ) == 1


def test_exclude_reserve_hides_standby(tmp_path: Path) -> None:
    db = tmp_path / "hppv.sqlite3"
    _seed_meeting(db, post_times={1: "13:00"})
    all_rows = fetch_racing_daily_race(db, race_no=1)
    assert any(r["horse_name"] == "後備馬1" for r in all_rows.rows)
    assert all_rows.total_count == 2

    filtered = fetch_racing_daily_race(db, race_no=1, exclude_reserve=True)
    names = [r["horse_name"] for r in filtered.rows]
    assert names == ["即時馬1"]
    assert filtered.total_count == 1


def test_pick_default_missing_post_time_skips() -> None:
    races = [
        RacingDailyRaceCard(race_no=1, horse_count=1, post_time=""),
        RacingDailyRaceCard(race_no=2, horse_count=1, post_time="14:00"),
    ]
    now = datetime(2026, 11, 8, 13, 0, tzinfo=HKT)
    assert pick_default_unstarted_race_no(
        races, race_date="2026/11/08", now=now
    ) == 2


def test_api_and_page_live_analysis(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from hppv import web_app as wa
    import hppv.racing_layout as rl

    db = tmp_path / "hppv.sqlite3"
    soccer = tmp_path / "soccer.sqlite3"
    _seed_meeting(
        db,
        post_times={1: "12:00", 2: "18:00", 3: "18:40"},
    )
    init_soccer_db(soccer)
    monkeypatch.setattr(wa, "DB_PATH", db)
    monkeypatch.setattr(wa, "SOCCER_DB_PATH", soccer)
    monkeypatch.setattr(rl, "layout_settings_path", lambda: tmp_path / "racing_layout_settings.json")

    frozen = datetime(2026, 11, 8, 13, 0, tzinfo=HKT)
    import hppv.racing_daily as rd

    class _DT(datetime):
        @classmethod
        def now(cls, tz=None):  # type: ignore[override]
            return frozen if tz is None else frozen

    monkeypatch.setattr(rd, "datetime", _DT)

    client = wa.app.test_client()

    r = client.get("/api/records/racing/racing_live_analysis")
    assert r.status_code == 200
    body = r.get_json()
    assert body["ok"] is True
    assert body["layout_key"] == LAYOUT_KEY_RACING_LIVE_ANALYSIS
    assert body["mode"] == "race"
    assert body["selected_race_no"] == 2
    assert len(body["races"]) == 3
    assert body["races"][0]["post_time"] == "12:00"
    assert body["total_count"] == 1
    assert body["rows"][0]["horse_name"] == "即時馬2"
    assert all(r["horse_name"] != "後備馬2" for r in body["rows"])
    assert all(c.get("default_visible") for c in body["catalog"])

    daily = client.get("/api/records/racing/racing_daily?race_no=2")
    dbody = daily.get_json()
    assert dbody["total_count"] == 2
    assert any(r["horse_name"] == "後備馬2" for r in dbody["rows"])

    r2 = client.get("/api/records/racing/racing_live_analysis?race_no=3")
    b2 = r2.get_json()
    assert b2["selected_race_no"] == 3
    assert b2["rows"][0]["horse_name"] == "即時馬3"

    page = client.get("/racing/live-analysis")
    assert page.status_code == 200
    html = page.get_data(as_text=True)
    assert "live-analysis-table" in html
    assert "live-analysis-race-chip" in html
    assert "btn-live-analysis-layout" in html
    assert "即時賽馬分析 — 版面設定" in html
    assert 'data-race-no="2"' in html
    assert 'aria-selected="true"' in html
    assert "/api/records/racing/racing_live_analysis" in html
    assert 'LAYOUT_KEY = "racing_live_analysis"' in html
    assert "hppv_racing_layout_bridge.js" in html
    assert "hppv_layout_panel.css" in html
    assert "hppv-layout-host" in html
    assert "HppvRacingLayoutBridge" in html
    assert "toggleHorseForm" in html
    assert "/api/racing/horse-form" in html
    assert 'class="live-horse-icon"' in html
    assert "horse form limit options missing" in html

    layout_get = client.get("/api/layout/racing/racing_live_analysis")
    assert layout_get.status_code == 200
    lg = layout_get.get_json()
    assert lg["ok"] is True
    assert lg["layout_key"] == LAYOUT_KEY_RACING_LIVE_ANALYSIS
