from __future__ import annotations

import logging
import sqlite3
from pathlib import Path
from typing import Any, Literal

from hppv.schema import (
    TRANSLATIONS_TABLE,
    translations_expected_columns,
    translations_schema_sql,
)
from hppv.soccer_db import get_connection

logger = logging.getLogger(__name__)

LangCode = Literal["zh-Hant", "en", "zh-Hans"]
SUPPORTED_LANGS: tuple[LangCode, ...] = ("zh-Hant", "en", "zh-Hans")
DEFAULT_LANG: LangCode = "zh-Hant"

# External lang code -> DB column
LANG_COLUMN: dict[str, str] = {
    "zh-Hant": "zh_hant",
    "en": "en",
    "zh-Hans": "zh_hans",
}

StatusFilter = Literal["all", "active", "disabled"]


class TranslationError(ValueError):
    """Validation / business rule error for translations maintenance."""


# Seed only used at init; never used as runtime fallback.
INITIAL_TRANSLATIONS: tuple[tuple[str, str, str, str], ...] = (
    # Nav / settings entry
    ("nav.system_settings", "系統設定", "System Settings", "系统设定"),
    ("nav.dashboard", "資訊板", "Dashboard", "资讯板"),
    ("nav.racing_info", "賽馬資訊", "Horse Racing", "赛马资讯"),
    (
        "racing_live_analysis",
        "即時賽馬分析",
        "Live Racing Analysis",
        "即时赛马分析",
    ),
    (
        "racing_live_analysis_title",
        "即時賽馬分析",
        "Live Racing Analysis",
        "即时赛马分析",
    ),
    (
        "racing_live_analysis_coming_soon",
        "暫無賽事資料",
        "No race data",
        "暂无赛事资料",
    ),
    (
        "racing.live_analysis.layout.mode_title",
        "即時賽馬分析 — 版面設定",
        "Live Racing Analysis — Layout Settings",
        "即时赛马分析 — 版面设置",
    ),
    (
        "racing.live_analysis.layout.table_name_value",
        "即時賽馬分析",
        "Live Racing Analysis",
        "即时赛马分析",
    ),
    (
        "racing.live_analysis.layout.sort_unsupported",
        "此欄位不支援排序",
        "This column does not support sorting",
        "此栏位不支持排序",
    ),
    (
        "racing.live_analysis.loading",
        "載入中…",
        "Loading…",
        "加载中…",
    ),
    (
        "racing.live_analysis.empty",
        "此場暫無出馬資料",
        "No starters for this race",
        "此场暂无出马资料",
    ),
    (
        "racing.live_analysis.error",
        "讀取失敗",
        "Failed to load",
        "读取失败",
    ),
    (
        "racing.live_analysis.retry",
        "重試",
        "Retry",
        "重试",
    ),
    (
        "ui.list_typography.font_label",
        "字型",
        "Font",
        "字体",
    ),
    (
        "ui.list_typography.size_label",
        "大小",
        "Size",
        "大小",
    ),
    (
        "ui.list_typography.font.jhenghei",
        "微軟正黑體",
        "Microsoft JhengHei",
        "微软正黑体",
    ),
    (
        "ui.list_typography.font.yahei",
        "微軟雅黑",
        "Microsoft YaHei",
        "微软雅黑",
    ),
    (
        "ui.list_typography.font.noto_sans_tc",
        "Noto Sans TC",
        "Noto Sans TC",
        "Noto Sans TC",
    ),
    (
        "ui.list_typography.font.arial",
        "Arial",
        "Arial",
        "Arial",
    ),
    (
        "ui.list_typography.font.georgia",
        "Georgia",
        "Georgia",
        "Georgia",
    ),
    (
        "ui.list_typography.font.consolas",
        "Consolas",
        "Consolas",
        "Consolas",
    ),
    (
        "ui.list_typography.size.9",
        "9",
        "9",
        "9",
    ),
    (
        "ui.list_typography.size.10",
        "10",
        "10",
        "10",
    ),
    (
        "ui.list_typography.size.12",
        "12",
        "12",
        "12",
    ),
    (
        "ui.list_typography.size.13",
        "13",
        "13",
        "13",
    ),
    (
        "ui.list_typography.size.14",
        "14",
        "14",
        "14",
    ),
    (
        "ui.list_typography.size.15",
        "15",
        "15",
        "15",
    ),
    (
        "ui.list_typography.size.16",
        "16",
        "16",
        "16",
    ),
    (
        "ui.list_typography.size.18",
        "18",
        "18",
        "18",
    ),
    ("nav.soccer_daily", "足球資訊", "Soccer Info", "足球资讯"),
    ("nav.language", "語言", "Language", "语言"),
    ("racing.info.title", "賽馬資訊", "Horse Racing", "赛马资讯"),
    ("racing.info.tab.matches", "每日賽事", "Daily Races", "每日赛事"),
    ("racing.info.tab.history", "賽馬往績", "Racing History", "赛马往绩"),
    (
        "racing.info.tab.standard_times",
        "標準時間",
        "Standard Times",
        "标准时间",
    ),
    (
        "racing.info.tab.draw_statistics",
        "檔位統計",
        "Draw Statistics",
        "档位统计",
    ),
    ("racing.info.tab.download", "下載資料", "Download Data", "下载资料"),
    ("racing.info.tab.tasks", "任務", "Tasks", "任务"),
    ("racing.download.request_type", "請求類型", "Request type", "请求类型"),
    ("racing.download.type.racecard", "下載排位表", "Download racecard", "下载排位表"),
    ("racing.download.type.odds", "更新即時賠率", "Update live odds", "更新即时赔率"),
    ("racing.download.type.daily_results", "即日賽果", "Same-day results", "即日赛果"),
    (
        "racing.download.type.results_period",
        "指定賽果時段",
        "Results by period",
        "指定赛果时段",
    ),
    (
        "racing.download.type.horses",
        "馬匹資料",
        "Horse data",
        "马匹资料",
    ),
    (
        "racing.download.type.standard_times",
        "標準時間",
        "Standard times",
        "标准时间",
    ),
    (
        "racing.download.type.draw_statistics",
        "檔位統計",
        "Draw statistics",
        "档位统计",
    ),
    ("racing.download.fetching_total", "下載中…", "Downloading…", "下载中…"),
    ("racing.download.processed", "處理記錄", "Records processed", "处理记录"),
    ("racing.download.progress", "進度", "Progress", "进度"),
    ("racing.download.updated", "已更新", "Updated", "已更新"),
    ("racing.download.skipped", "已略過", "Skipped", "已略过"),
    ("racing.download.failed", "失敗", "Failed", "失败"),
    ("racing.download.ingest_ok", "成功", "Success", "成功"),
    ("racing.download.ingest_partial", "部分失敗", "Partial failure", "部分失败"),
    ("racing.download.meetings_scanned", "已掃描賽日", "Meetings scanned", "已扫描赛日"),
    (
        "racing.download.meetings_with_results",
        "有賽果賽日",
        "Meetings with results",
        "有赛果赛日",
    ),
    ("racing.download.venue_codes", "場地", "Venues", "场地"),
    ("racing.task.update_racecard", "更新排位表", "Update racecard", "更新排位表"),
    ("racing.task.update_odds", "更新即時賠率", "Update live odds", "更新即时赔率"),
    ("racing.task.update_daily_results", "即日賽果", "Same-day results", "即日赛果"),
    ("racing.task.update_horses", "馬匹資料", "Horse data", "马匹资料"),
    (
        "racing.task.update_standard_times",
        "標準時間",
        "Standard times",
        "标准时间",
    ),
    (
        "racing.task.update_draw_statistics",
        "檔位統計",
        "Draw statistics",
        "档位统计",
    ),
    (
        "racing.task.type.draw_statistics",
        "檔位統計",
        "Draw statistics",
        "档位统计",
    ),
    (
        "racing.task.racecard_scope_note",
        "經 whitelist raceMeetings 下載排位；只更新對應欄位，不刪 starters、不寫賽果。",
        "Downloads racecard via whitelist raceMeetings; updates mapped columns only; does not delete starters or write results.",
        "经 whitelist raceMeetings 下载排位；只更新对应栏位，不删 starters、不写赛果。",
    ),
    (
        "racing.task.odds_scope_note",
        "單一賠率路徑：sp4e_racing_pmPool WIN oddsNodes → 即時賠率；缺值略過不清除。",
        "Single odds path: sp4e_racing_pmPool WIN oddsNodes → live odds; missing values skip without clearing.",
        "单一赔率路径：sp4e_racing_pmPool WIN oddsNodes → 即时赔率；缺值略过不清除。",
    ),
    (
        "racing.task.daily_results_scope_note",
        "經 whitelist raceMeetings 的 finalPosition 寫入往績；重複略過（INSERT OR IGNORE）。",
        "Writes race_records from whitelist raceMeetings finalPosition; duplicates skipped (INSERT OR IGNORE).",
        "经 whitelist raceMeetings 的 finalPosition 写入往绩；重复略过（INSERT OR IGNORE）。",
    ),
    (
        "racing.task.horses_scope_note",
        "經馬會評分名單 HTML 寫入 horses；新馬新增，已存在只補空白／烙號占位名稱，不覆蓋已有正確馬名。",
        "Writes horses from HKJC rating-list HTML; inserts new rows and fills blank/placeholder names only; does not overwrite real names.",
        "经马会评分名单 HTML 写入 horses；新马新增，已存在只补空白／烙号占位名称，不覆盖已有正确马名。",
    ),
    (
        "racing.task.standard_times_scope_note",
        "每年下載當年度馬會標準時間 PDF（建議間隔 1 年）；寫入 racing_standard_times（含分段），以 published_on 保留版本；未登記年份 URL 會失敗。",
        "Downloads the current-year HKJC standard-times PDF (suggested interval 1 year); writes racing_standard_times with sectionals; keeps versions by published_on; unregistered year URLs fail.",
        "每年下载当年度马会标准时间 PDF（建议间隔 1 年）；写入 racing_standard_times（含分段），以 published_on 保留版本；未登记年份 URL 会失败。",
    ),
    (
        "racing.task.draw_statistics_scope_note",
        "經馬會檔位統計進階搜尋（最新馬季、Going=ALL、ST/HV）寫入 racing_draw_statistics；預設停用，間隔 24 小時（1 day）。",
        "Writes racing_draw_statistics from HKJC drawadvsearch (latest season, Going=ALL, ST/HV); default disabled; interval 24 hours (1 day).",
        "经马会档位统计进阶搜寻（最新马季、Going=ALL、ST/HV）写入 racing_draw_statistics；默认停用，间隔 24 小时（1 day）。",
    ),
    (
        "racing.download.draw_statistics_hint",
        "來源為馬會檔位統計進階搜尋；最新馬季 × Going=ALL × STT/STA/HVT 全組合；寫入出賽／冠亞季殿及百分比，並計算勝出／入位／負。",
        "Source is HKJC drawadvsearch; latest season × Going=ALL × STT/STA/HVT; writes runners/win-place counts and percentages; derives win/in-place/lose counts.",
        "来源为马会档位统计进阶搜寻；最新马季 × Going=ALL × STT/STA/HVT 全组合；写入出赛／冠亚季殿及百分比，并计算胜出／入位／负。",
    ),
    ("racing.draw_statistics.title", "檔位統計", "Draw Statistics", "档位统计"),
    ("racing.draw_statistics.search_label", "搜尋", "Search", "搜索"),
    (
        "racing.draw_statistics.search_placeholder",
        "搜尋馬場、欄杆、途程或檔位…",
        "Search venue, rail, distance or draw…",
        "搜索马场、栏杆、途程或档位…",
    ),
    ("racing.draw_statistics.filter.all", "全部", "All", "全部"),
    ("racing.draw_statistics.filter.venue", "馬場", "Venue", "马场"),
    ("racing.draw_statistics.filter.rail", "欄杆", "Rail", "栏杆"),
    ("racing.draw_statistics.filter.distance", "途程", "Distance", "途程"),
    ("racing.draw_statistics.filter.draw", "檔位", "Draw", "档位"),
    ("racing.draw_statistics.layout", "欄位設定", "Layout", "栏位设定"),
    (
        "racing.draw_statistics.layout.mode_title",
        "檔位統計欄位設定",
        "Draw statistics layout",
        "档位统计栏位设定",
    ),
    (
        "racing.draw_statistics.layout.table_name_value",
        "檔位統計",
        "Draw statistics",
        "档位统计",
    ),
    ("racing.draw_statistics.loading", "載入中…", "Loading…", "载入中…"),
    ("racing.draw_statistics.empty", "沒有資料", "No data", "没有资料"),
    ("racing.draw_statistics.error", "載入失敗", "Load failed", "载入失败"),
    ("racing.draw_statistics.retry", "重試", "Retry", "重试"),
    ("racing.draw_statistics.pager.nav", "分頁", "Pager", "分页"),
    ("racing.draw_statistics.pager.first", "第一頁", "First page", "第一页"),
    ("racing.draw_statistics.pager.prev", "上一頁", "Previous page", "上一页"),
    ("racing.draw_statistics.pager.next", "下一頁", "Next page", "下一页"),
    ("racing.draw_statistics.pager.last", "最後一頁", "Last page", "最后一页"),
    ("racing.draw_statistics.col.venue_code", "馬場", "Venue", "马场"),
    ("racing.draw_statistics.col.track_type", "跑道", "Track", "跑道"),
    ("racing.draw_statistics.col.rail_position", "欄杆位置", "Rail", "栏杆位置"),
    ("racing.draw_statistics.col.distance_m", "途程", "Distance", "途程"),
    ("racing.draw_statistics.col.draw_no", "檔位", "Draw", "档位"),
    ("racing.draw_statistics.col.starts", "出賽次數", "Starts", "出赛次数"),
    ("racing.draw_statistics.col.wins", "冠", "Win", "冠"),
    ("racing.draw_statistics.col.seconds", "亞", "2nd", "亚"),
    ("racing.draw_statistics.col.thirds", "季", "3rd", "季"),
    ("racing.draw_statistics.col.fourths", "殿", "4th", "殿"),
    ("racing.draw_statistics.col.win_pct", "勝出率", "W", "胜出率"),
    ("racing.draw_statistics.col.quinella_pct", "入Q率", "Q", "入Q率"),
    ("racing.draw_statistics.col.place_pct", "上名率", "P", "上名率"),
    ("racing.draw_statistics.col.top4_pct", "前4名率", "F", "前4名率"),
    ("racing.draw_statistics.col.win_count", "勝出次數", "Win count", "胜出次数"),
    ("racing.draw_statistics.col.in_place_count", "入位次數", "In-place count", "入位次数"),
    ("racing.draw_statistics.col.lose_count", "負次數", "Lose count", "负次数"),
    ("racing.draw_statistics.col.source", "來源", "Source", "来源"),
    ("racing.draw_statistics.col.source_url", "來源URL", "Source URL", "来源URL"),
    ("racing.draw_statistics.col.fetched_at", "下載時間", "Fetched at", "下载时间"),
    ("racing.draw_statistics.col.updated_at", "寫入時間", "Updated at", "写入时间"),
    ("racing.draw_statistics.col.id", "記錄ID", "Record ID", "记录ID"),
    ("racing.draw_statistics.col.desc.venue_code", "ST / HV", "ST / HV", "ST / HV"),
    ("racing.draw_statistics.col.desc.track_type", "TURF / AWT", "TURF / AWT", "TURF / AWT"),
    (
        "racing.draw_statistics.col.desc.rail_position",
        "欄杆位置，例如 C+3；全天候可為空",
        "Rail position e.g. C+3; empty for AWT",
        "栏杆位置，例如 C+3；全天候可为空",
    ),
    ("racing.draw_statistics.col.desc.distance_m", "途程（米）", "Distance in metres", "途程（米）"),
    ("racing.draw_statistics.col.desc.draw_no", "檔位號碼", "Barrier draw number", "档位号码"),
    ("racing.draw_statistics.col.desc.starts", "HKJC 出賽次數", "HKJC runners / starts", "HKJC 出赛次数"),
    ("racing.draw_statistics.col.desc.wins", "HKJC 冠", "HKJC wins", "HKJC 冠"),
    ("racing.draw_statistics.col.desc.seconds", "HKJC 亞", "HKJC seconds", "HKJC 亚"),
    ("racing.draw_statistics.col.desc.thirds", "HKJC 季", "HKJC thirds", "HKJC 季"),
    ("racing.draw_statistics.col.desc.fourths", "HKJC 殿", "HKJC fourths", "HKJC 殿"),
    ("racing.draw_statistics.col.desc.win_pct", "HKJC 勝出率 %", "HKJC win %", "HKJC 胜出率 %"),
    ("racing.draw_statistics.col.desc.quinella_pct", "HKJC 入Q率 %", "HKJC quinella %", "HKJC 入Q率 %"),
    ("racing.draw_statistics.col.desc.place_pct", "HKJC 上名率 %", "HKJC place %", "HKJC 上名率 %"),
    ("racing.draw_statistics.col.desc.top4_pct", "HKJC 前4名率 %", "HKJC top-4 %", "HKJC 前4名率 %"),
    (
        "racing.draw_statistics.col.desc.win_count",
        "勝出次數＝冠",
        "Win count = wins",
        "胜出次数＝冠",
    ),
    (
        "racing.draw_statistics.col.desc.in_place_count",
        "入位次數＝亞＋季＋殿",
        "In-place = 2nd+3rd+4th",
        "入位次数＝亚＋季＋殿",
    ),
    (
        "racing.draw_statistics.col.desc.lose_count",
        "負次數＝出賽−冠−亞−季−殿",
        "Lose = starts−win−2nd−3rd−4th",
        "负次数＝出赛−冠−亚−季−殿",
    ),
    ("racing.draw_statistics.col.desc.source", "來源識別", "Source id", "来源识别"),
    ("racing.draw_statistics.col.desc.source_url", "來源頁 URL", "Source page URL", "来源页 URL"),
    ("racing.draw_statistics.col.desc.fetched_at", "下載時間", "Fetch timestamp", "下载时间"),
    ("racing.draw_statistics.col.desc.updated_at", "寫入時間", "Upsert timestamp", "写入时间"),
    ("racing.draw_statistics.col.desc.id", "資料庫主鍵", "Database primary key", "数据库主键"),

    (
        "racing.download.standard_times_hint",
        "來源為馬會年度標準時間 PDF；variables.years 為已登記年份清單（可改）；寫入標準時間與分段，以 published_on 保留歷年版本。",
        "Source is HKJC yearly standard-times PDF; variables.years lists registered years; writes times and sectionals; keeps versions by published_on.",
        "来源为马会年度标准时间 PDF；variables.years 为已登记年份清单（可改）；写入标准时间与分段，以 published_on 保留历年版本。",
    ),
    ("soccer.daily.task.unit.year", "year", "year", "year"),
    ("racing.standard_times.title", "標準時間", "Standard Times", "标准时间"),
    ("racing.standard_times.search_label", "搜尋", "Search", "搜索"),
    (
        "racing.standard_times.search_placeholder",
        "搜尋場地、班次、途程或時間…",
        "Search venue, class, distance or time…",
        "搜索场地、班次、途程或时间…",
    ),
    (
        "racing.standard_times.filter.all_records",
        "所有版本",
        "All versions",
        "所有版本",
    ),
    (
        "racing.standard_times.date",
        "版本日期",
        "Published on",
        "版本日期",
    ),
    ("racing.standard_times.prev_day", "前一版", "Previous", "前一版"),
    ("racing.standard_times.next_day", "後一版", "Next", "后一版"),
    ("racing.standard_times.layout", "欄位設定", "Layout", "栏位设定"),
    (
        "racing.standard_times.layout.mode_title",
        "標準時間欄位設定",
        "Standard times layout",
        "标准时间栏位设定",
    ),
    (
        "racing.standard_times.layout.table_name_value",
        "標準時間",
        "Standard times",
        "标准时间",
    ),
    ("racing.standard_times.loading", "載入中…", "Loading…", "载入中…"),
    ("racing.standard_times.empty", "沒有資料", "No data", "没有资料"),
    ("racing.standard_times.error", "載入失敗", "Load failed", "载入失败"),
    ("racing.standard_times.retry", "重試", "Retry", "重试"),
    ("racing.standard_times.pager.nav", "分頁", "Pager", "分页"),
    ("racing.standard_times.pager.first", "第一頁", "First page", "第一页"),
    ("racing.standard_times.pager.prev", "上一頁", "Previous page", "上一页"),
    ("racing.standard_times.pager.next", "下一頁", "Next page", "下一页"),
    ("racing.standard_times.pager.last", "最後一頁", "Last page", "最后一页"),
    (
        "racing.standard_times.col.published_on",
        "版本日期",
        "Published on",
        "版本日期",
    ),
    ("racing.standard_times.col.source_year", "來源年", "Source year", "来源年"),
    ("racing.standard_times.col.venue_code", "馬場", "Venue", "马场"),
    ("racing.standard_times.col.track_type", "跑道", "Track", "跑道"),
    ("racing.standard_times.col.distance_m", "途程", "Distance", "途程"),
    ("racing.standard_times.col.class_band", "班次", "Class", "班次"),
    (
        "racing.standard_times.col.standard_time",
        "標準時間",
        "Standard time",
        "标准时间",
    ),
    ("racing.standard_times.col.sec_1", "分段1", "Sec 1", "分段1"),
    ("racing.standard_times.col.sec_2", "分段2", "Sec 2", "分段2"),
    ("racing.standard_times.col.sec_3", "分段3", "Sec 3", "分段3"),
    ("racing.standard_times.col.sec_4", "分段4", "Sec 4", "分段4"),
    ("racing.standard_times.col.sec_5", "分段5", "Sec 5", "分段5"),
    ("racing.standard_times.col.sec_6", "分段6", "Sec 6", "分段6"),
    ("racing.standard_times.col.id", "記錄ID", "Record ID", "记录ID"),
    (
        "racing.standard_times.col.desc.published_on",
        "PDF 公布日期（版本鍵之一）",
        "PDF publish date (version key)",
        "PDF 公布日期（版本键之一）",
    ),
    (
        "racing.standard_times.col.desc.source_year",
        "下載所用年度 PDF",
        "Year of the downloaded PDF",
        "下载所用年度 PDF",
    ),
    (
        "racing.standard_times.col.desc.venue_code",
        "ST / HV",
        "ST / HV",
        "ST / HV",
    ),
    (
        "racing.standard_times.col.desc.track_type",
        "TURF / AWT",
        "TURF / AWT",
        "TURF / AWT",
    ),
    (
        "racing.standard_times.col.desc.distance_m",
        "途程（米）",
        "Distance in metres",
        "途程（米）",
    ),
    (
        "racing.standard_times.col.desc.class_band",
        "Group / Class 1–5 / Griffin",
        "Group / Class 1–5 / Griffin",
        "Group / Class 1–5 / Griffin",
    ),
    (
        "racing.standard_times.col.desc.standard_time",
        "標準全場時間",
        "Standard finishing time",
        "标准全场时间",
    ),
    (
        "racing.standard_times.col.desc.sec_1",
        "參考分段時間欄位 1",
        "Reference sectional column 1",
        "参考分段时间栏位 1",
    ),
    (
        "racing.standard_times.col.desc.sec_2",
        "參考分段時間欄位 2",
        "Reference sectional column 2",
        "参考分段时间栏位 2",
    ),
    (
        "racing.standard_times.col.desc.sec_3",
        "參考分段時間欄位 3",
        "Reference sectional column 3",
        "参考分段时间栏位 3",
    ),
    (
        "racing.standard_times.col.desc.sec_4",
        "參考分段時間欄位 4",
        "Reference sectional column 4",
        "参考分段时间栏位 4",
    ),
    (
        "racing.standard_times.col.desc.sec_5",
        "參考分段時間欄位 5",
        "Reference sectional column 5",
        "参考分段时间栏位 5",
    ),
    (
        "racing.standard_times.col.desc.sec_6",
        "參考分段時間欄位 6",
        "Reference sectional column 6",
        "参考分段时间栏位 6",
    ),
    (
        "racing.standard_times.col.desc.id",
        "資料庫主鍵",
        "Database primary key",
        "数据库主键",
    ),
    (
        "racing.download.results_period_hint",
        "在 Request 填 startDate／endDate（YYYY-MM-DD）與 venueCodes（ST/HV）；來源為馬會 localresults，寫入往績且重複略過。",
        "Set startDate/endDate (YYYY-MM-DD) and venueCodes (ST/HV) in Request; source is HKJC localresults; writes history and skips duplicates.",
        "在 Request 填 startDate／endDate（YYYY-MM-DD）与 venueCodes（ST/HV）；来源为马会 localresults，写入往绩且重复略过。",
    ),
    (
        "racing.download.horses_hint",
        "來源為馬會評分名單 HTML；新馬新增；已存在則只補空白／烙號占位馬名，不覆蓋已有正確名稱。",
        "Source is HKJC rating-list HTML; inserts new horses; existing rows only fill blank/placeholder names without overwriting good names.",
        "来源为马会评分名单 HTML；新马新增；已存在则只补空白／烙号占位马名，不覆盖已有正确名称。",
    ),
    ("racing.history.title", "賽馬往績", "Racing History", "赛马往绩"),
    ("racing.history.search_label", "搜尋", "Search", "搜索"),
    (
        "racing.history.search_placeholder",
        "搜尋馬名、編號、騎師或練馬師…",
        "Search horse, id, jockey or trainer…",
        "搜索马名、编号、骑师或练马师…",
    ),
    # Shared history search-condition labels (soccer + racing). Canonical wording.
    ("history.search_op.label", "條件", "Condition", "条件"),
    ("history.search_op.approx", "近似", "Approximate", "近似"),
    ("history.search_op.eq", "等於", "Equals", "等于"),
    ("history.search_op.ne", "不等於", "Not equal", "不等于"),
    ("history.search_op.contains", "包含", "Contains", "包含"),
    ("history.search_op.not_contains", "不包含", "Does not contain", "不包含"),
    ("history.search_op.starts", "開頭是", "Starts with", "开头是"),
    ("history.search_op.ends", "結尾是", "Ends with", "结尾是"),
    # Compatibility aliases — same text as history.search_op.*; UI uses shared keys.
    ("racing.history.search_op.label", "條件", "Condition", "条件"),
    ("racing.history.search_op.approx", "近似", "Approximate", "近似"),
    ("racing.history.search_op.eq", "等於", "Equals", "等于"),
    ("racing.history.search_op.ne", "不等於", "Not equal", "不等于"),
    ("racing.history.search_op.contains", "包含", "Contains", "包含"),
    ("racing.history.search_op.not_contains", "不包含", "Does not contain", "不包含"),
    ("racing.history.search_op.starts", "開頭是", "Starts with", "开头是"),
    ("racing.history.search_op.ends", "結尾是", "Ends with", "结尾是"),
    ("racing.history.filter.all_records", "所有賽績", "All records", "所有赛绩"),
    ("racing.history.date", "賽日", "Race date", "赛日"),
    ("racing.history.prev_day", "前一天", "Previous day", "前一天"),
    ("racing.history.next_day", "後一天", "Next day", "后一天"),
    ("racing.history.layout", "版面設定", "Layout", "版面设定"),
    (
        "racing.history.layout.mode_title",
        "賽馬往績 — 版面設定",
        "Racing History — Layout Settings",
        "赛马往绩 — 版面设置",
    ),
    (
        "racing.history.layout.table_name_value",
        "賽馬往績",
        "Racing History",
        "赛马往绩",
    ),
    (
        "racing.history.layout.sort_unsupported",
        "此欄位不支援排序",
        "This column does not support sorting",
        "此栏位不支持排序",
    ),
    # Compatibility aliases; UI chrome uses soccer.daily.layout.* shared keys.
    ("racing.history.layout.save", "儲存版面設定", "Save layout", "保存版面设定"),
    ("racing.history.layout.cancel", "取消", "Cancel", "取消"),
    ("racing.history.layout.reset", "恢復預設", "Restore defaults", "恢复默认"),
    ("racing.history.layout.visible", "顯示", "Show", "显示"),
    ("racing.history.layout.column", "欄位名稱", "Column name", "栏位名称"),
    ("racing.history.layout.width", "欄寬", "Width", "栏宽"),
    ("racing.history.layout.sort", "排序方向", "Sort", "排序方向"),
    ("racing.history.layout.move_up", "上移", "Move up", "上移"),
    ("racing.history.layout.move_down", "下移", "Move down", "下移"),
    ("racing.history.layout.saved", "版面設定已儲存", "Layout saved", "版面设定已保存"),
    ("racing.history.layout.save_failed", "版面設定儲存失敗", "Failed to save layout", "版面设定保存失败"),
    ("racing.history.pager.nav", "賽馬往績分頁", "Racing history pager", "赛马往绩分页"),
    ("racing.history.pager.status", "頁次／總頁／總筆數", "Page / pages / rows", "页次／总页／总笔数"),
    ("racing.history.pager.first", "第一頁", "First page", "第一页"),
    ("racing.history.pager.prev", "上一頁", "Previous page", "上一页"),
    ("racing.history.pager.next", "下一頁", "Next page", "下一页"),
    ("racing.history.pager.last", "最後一頁", "Last page", "最后一页"),
    ("racing.history.loading", "載入中…", "Loading…", "载入中…"),
    ("racing.history.empty", "沒有符合條件的賽績", "No matching race records", "没有符合条件的赛绩"),
    ("racing.history.error", "查詢失敗", "Query failed", "查询失败"),
    ("racing.history.retry", "重試", "Retry", "重试"),
    ("racing.history.export.tip", "匯出", "Export", "导出"),
    ("racing.history.export.title", "匯出賽馬往績", "Export racing history", "导出赛马往绩"),
    ("racing.history.export.file_type", "檔案類型", "File type", "档案类型"),
    ("racing.history.export.filename", "檔案名稱", "File name", "档案名称"),
    ("racing.history.export.confirm", "匯出", "Export", "导出"),
    ("racing.history.export.cancel", "取消", "Cancel", "取消"),
    ("racing.history.export.ok", "匯出完成", "Export completed", "导出完成"),
    ("racing.history.export.failed", "匯出失敗", "Export failed", "导出失败"),
    ("racing.history.col.id", "記錄ID", "Record ID", "记录ID"),
    ("racing.history.col.horse_id", "馬匹編號", "Horse ID", "马匹编号"),
    ("racing.history.col.brand_no", "烙號", "Brand No.", "烙号"),
    ("racing.history.col.name_zh", "馬名（中）", "Horse name (ZH)", "马名（中）"),
    ("racing.history.col.name_en", "馬名（英）", "Horse name (EN)", "马名（英）"),
    ("racing.history.col.race_date", "賽日", "Race date", "赛日"),
    ("racing.history.col.venue", "馬場", "Venue", "马场"),
    ("racing.history.col.race_no", "場次", "Race no.", "场次"),
    ("racing.history.col.course", "跑道", "Course", "跑道"),
    ("racing.history.col.distance", "距離", "Distance", "距离"),
    ("racing.history.col.going", "場地狀況", "Going", "场地状况"),
    ("racing.history.col.class_band", "班次", "Class", "班次"),
    ("racing.history.col.draw", "檔位", "Draw", "档位"),
    ("racing.history.col.rating", "評分", "Rating", "评分"),
    ("racing.history.col.handicap", "負磅", "Handicap", "负磅"),
    ("racing.history.col.jockey", "騎師", "Jockey", "骑师"),
    ("racing.history.col.trainer", "練馬師", "Trainer", "练马师"),
    ("racing.history.col.finish_pos", "名次", "Finish", "名次"),
    ("racing.history.col.running_pos", "沿途走位", "Running position", "沿途走位"),
    ("racing.history.col.win_odds", "賠率", "Win odds", "赔率"),
    ("racing.history.col.time", "時間", "Time", "时间"),
    ("racing.history.col.prize", "獎金", "Prize", "奖金"),
    (
        "racing.history.col.desc.race_date",
        "比賽日期（race_records.race_date）",
        "Race date (race_records.race_date)",
        "比赛日期（race_records.race_date）",
    ),
    (
        "racing.history.col.desc.horse_id",
        "馬匹編號（race_records.horse_id）",
        "Horse ID (race_records.horse_id)",
        "马匹编号（race_records.horse_id）",
    ),
    (
        "racing.history.col.desc.brand_no",
        "烙號（horses.brand_no）",
        "Brand no. (horses.brand_no)",
        "烙号（horses.brand_no）",
    ),
    (
        "racing.history.col.desc.name_zh",
        "馬名中文（horses.name_zh）",
        "Horse name ZH (horses.name_zh)",
        "马名中文（horses.name_zh）",
    ),
    (
        "racing.history.col.desc.name_en",
        "馬名英文（horses.name_en）",
        "Horse name EN (horses.name_en)",
        "马名英文（horses.name_en）",
    ),
    (
        "racing.history.col.desc.venue",
        "馬場（race_records.venue）",
        "Venue (race_records.venue)",
        "马场（race_records.venue）",
    ),
    (
        "racing.history.col.desc.race_no",
        "場次（race_records.race_no）",
        "Race no. (race_records.race_no)",
        "场次（race_records.race_no）",
    ),
    (
        "racing.history.col.desc.course",
        "跑道（race_records.course）",
        "Course (race_records.course)",
        "跑道（race_records.course）",
    ),
    (
        "racing.history.col.desc.distance",
        "途程（race_records.distance）",
        "Distance (race_records.distance)",
        "途程（race_records.distance）",
    ),
    (
        "racing.history.col.desc.going",
        "場地狀況（race_records.going）",
        "Going (race_records.going)",
        "场地状况（race_records.going）",
    ),
    (
        "racing.history.col.desc.class_band",
        "班次（race_records.class_band）",
        "Class (race_records.class_band)",
        "班次（race_records.class_band）",
    ),
    (
        "racing.history.col.desc.draw",
        "檔位（race_records.draw）",
        "Draw (race_records.draw)",
        "档位（race_records.draw）",
    ),
    (
        "racing.history.col.desc.rating",
        "評分（race_records.rating）",
        "Rating (race_records.rating)",
        "评分（race_records.rating）",
    ),
    (
        "racing.history.col.desc.handicap",
        "負磅（race_records.handicap）",
        "Handicap (race_records.handicap)",
        "负磅（race_records.handicap）",
    ),
    (
        "racing.history.col.desc.jockey",
        "騎師（race_records.jockey）",
        "Jockey (race_records.jockey)",
        "骑师（race_records.jockey）",
    ),
    (
        "racing.history.col.desc.trainer",
        "練馬師（race_records.trainer）",
        "Trainer (race_records.trainer)",
        "练马师（race_records.trainer）",
    ),
    (
        "racing.history.col.desc.finish_pos",
        "名次（race_records.finish_pos）",
        "Finish position (race_records.finish_pos)",
        "名次（race_records.finish_pos）",
    ),
    (
        "racing.history.col.desc.running_pos",
        "沿途走位（race_records.running_pos）",
        "Running position (race_records.running_pos)",
        "沿途走位（race_records.running_pos）",
    ),
    (
        "racing.history.col.desc.win_odds",
        "獨贏賠率（race_records.win_odds）",
        "Win odds (race_records.win_odds)",
        "独赢赔率（race_records.win_odds）",
    ),
    (
        "racing.history.col.desc.time",
        "完成時間（race_records.time）",
        "Finish time (race_records.time)",
        "完成时间（race_records.time）",
    ),
    (
        "racing.history.col.desc.prize",
        "獎金（race_records.prize）",
        "Prize (race_records.prize)",
        "奖金（race_records.prize）",
    ),
    (
        "racing.history.col.desc.id",
        "記錄主鍵（race_records.id）",
        "Record primary key (race_records.id)",
        "记录主键（race_records.id）",
    ),
    # Racing daily (racecard) — UI chrome + columns
    ("racing.daily.title", "每日賽事", "Daily Races", "每日赛事"),
    (
        "racing.daily.layout.mode_title",
        "每日賽事 — 版面設定",
        "Daily Races — Layout Settings",
        "每日赛事 — 版面设置",
    ),
    (
        "racing.daily.layout.table_name_value",
        "每日賽事",
        "Daily Races",
        "每日赛事",
    ),
    (
        "racing.daily.layout.sort_unsupported",
        "此欄位不支援排序",
        "This column does not support sorting",
        "此栏位不支持排序",
    ),
    ("racing.daily.layout.reset", "恢復預設", "Restore defaults", "恢复默认"),
    ("racing.daily.layout", "版面設定", "Layout", "版面设定"),
    ("racing.daily.filter.all_records", "所有賽日", "All race days", "所有赛日"),
    ("racing.daily.date", "賽日", "Race date", "赛日"),
    ("racing.daily.prev_day", "前一天", "Previous day", "前一天"),
    ("racing.daily.next_day", "後一天", "Next day", "后一天"),
    ("racing.daily.search_label", "搜尋", "Search", "搜索"),
    (
        "racing.daily.search_placeholder",
        "搜尋馬名、馬號、騎師、練馬師或賽事…",
        "Search horse, no., jockey, trainer or event…",
        "搜索马名、马号、骑师、练马师或赛事…",
    ),
    ("racing.daily.pager.nav", "每日賽事分頁", "Daily races pager", "每日赛事分页"),
    ("racing.daily.pager.first", "第一頁", "First page", "第一页"),
    ("racing.daily.pager.prev", "上一頁", "Previous page", "上一页"),
    ("racing.daily.pager.next", "下一頁", "Next page", "下一页"),
    ("racing.daily.pager.last", "最後一頁", "Last page", "最后一页"),
    ("racing.daily.loading", "載入中…", "Loading…", "载入中…"),
    ("racing.daily.empty", "此場沒有排位資料", "No starters for this race", "此场没有排位资料"),
    ("racing.daily.error", "查詢失敗", "Query failed", "查询失败"),
    ("racing.daily.retry", "重試", "Retry", "重试"),
    ("racing.daily.export.tip", "匯出", "Export", "导出"),
    ("racing.daily.export.title", "匯出每日賽事", "Export daily races", "导出每日赛事"),
    ("racing.daily.export.file_type", "檔案類型", "File type", "档案类型"),
    ("racing.daily.export.filename", "檔案名稱", "File name", "档案名称"),
    ("racing.daily.export.confirm", "匯出", "Export", "导出"),
    ("racing.daily.export.cancel", "取消", "Cancel", "取消"),
    ("racing.daily.export.ok", "匯出完成", "Export completed", "导出完成"),
    ("racing.daily.export.failed", "匯出失敗", "Export failed", "导出失败"),
    (
        "racing.daily.export.no_race",
        "請先選擇有效場次後再匯出",
        "Select a valid race before exporting",
        "请先选择有效场次后再导出",
    ),
    (
        "racing.daily.export.no_rows",
        "此場沒有可匯出的馬匹資料",
        "No horses to export for this race",
        "此场没有可导出的马匹资料",
    ),
    ("racing.daily.races.nav", "場次", "Races", "场次"),
    (
        "racing.daily.race_card.label",
        "第 {n} 場",
        "Race {n}",
        "第 {n} 场",
    ),
    (
        "racing.daily.horse_history.tip",
        "馬匹往績",
        "Horse History",
        "马匹往绩",
    ),
    # Racing horse form panel (daily expand; mirrors soccer.match_form)
    ("racing.horse_form.title", "馬匹往績分析", "Horse form", "马匹往绩分析"),
    ("racing.horse_form.tooltip", "馬匹往績分析", "Horse form", "马匹往绩分析"),
    ("racing.horse_form.cutoff", "截至本場賽日前", "Before this race date", "截至本场赛日前"),
    ("racing.horse_form.same_distance", "同場同程往績", "Same venue + distance", "同场同程往绩"),
    ("racing.horse_form.recent", "馬匹近場往績", "Recent form", "马匹近场往绩"),
    ("racing.horse_form.summary", "其他統計資料", "Other statistics", "其他统计资料"),
    (
        "racing.horse_form.summary_st",
        "其他統計資料",
        "Other statistics",
        "其他统计资料",
    ),
    (
        "racing.horse_form.other_stats.line",
        "{label}（{code}）有效出賽 {valid}／{total} 場",
        "{label} ({code}) valid {valid}/{total}",
        "{label}（{code}）有效出赛 {valid}／{total} 场",
    ),
    ("racing.horse_form.other_stats.hv", "跑馬地", "Happy Valley", "跑马地"),
    ("racing.horse_form.other_stats.st", "沙田", "Sha Tin", "沙田"),
    ("racing.horse_form.other_stats.awt", "全天候", "AWT", "全天候"),
    (
        "racing.horse_form.same_venue_distance_win",
        "{venue} 同程勝率 {rate}",
        "{venue} same-distance win {rate}",
        "{venue} 同程胜率 {rate}",
    ),
    ("racing.horse_form.limit", "場次", "Runs", "场次"),
    ("racing.horse_form.recent_limit_all", "全部", "All", "全部"),
    ("racing.horse_form.recent_limit_n", "{n} 場", "{n} runs", "{n} 场"),
    ("racing.horse_form.filter_all", "全部", "All", "全部"),
    ("racing.horse_form.filter_same_venue", "同馬場", "Same venue", "同马场"),
    ("racing.horse_form.filter_same_distance", "同程", "Same distance", "同程"),
    ("racing.horse_form.col.date", "日期", "Date", "日期"),
    ("racing.horse_form.col.venue", "馬場", "Venue", "马场"),
    ("racing.horse_form.col.distance", "途程", "Distance", "途程"),
    ("racing.horse_form.col.class", "班次", "Class", "班次"),
    ("racing.horse_form.col.draw", "檔位", "Draw", "档位"),
    ("racing.horse_form.col.handicap", "負磅", "Weight", "负磅"),
    ("racing.horse_form.col.jockey", "騎師", "Jockey", "骑师"),
    ("racing.horse_form.col.rating", "評分", "Rating", "评分"),
    ("racing.horse_form.col.finish", "名次", "Place", "名次"),
    ("racing.horse_form.col.running", "走勢", "Running", "走势"),
    ("racing.horse_form.col.time", "時間", "Time", "时间"),
    ("racing.horse_form.col.odds", "最後賠率", "Final odds", "最后赔率"),
    ("racing.horse_form.stat.first", "第 1 名", "1st", "第 1 名"),
    ("racing.horse_form.stat.second", "第 2 名", "2nd", "第 2 名"),
    ("racing.horse_form.stat.third", "第 3 名", "3rd", "第 3 名"),
    ("racing.horse_form.stat.fourth", "第 4 名", "4th", "第 4 名"),
    ("racing.horse_form.stat.other", "其餘名次", "Other places", "其余名次"),
    ("racing.horse_form.stat.withdrawn", "退出", "Withdrawn", "退出"),
    ("racing.horse_form.stat.unknown", "未計入", "Uncounted", "未计入"),
    ("racing.horse_form.stat.win_rate", "勝出率", "Win rate", "胜出率"),
    ("racing.horse_form.stat.place_rate", "前三名率", "Top-3 rate", "前三名率"),
    ("racing.horse_form.stat.valid", "有效出賽", "Valid runs", "有效出赛"),
    ("racing.horse_form.stat.no_valid", "無有效出賽", "No valid runs", "无有效出赛"),
    ("racing.horse_form.played_of", "／{total} 場", " / {total}", "／{total} 场"),
    ("racing.horse_form.handicap_stats", "負磅統計", "Handicap stats", "负磅统计"),
    (
        "racing.horse_form.handicap_stats.today",
        "負磅統計（今日負磅：{handicap} 磅）",
        "Handicap stats (today: {handicap} lb)",
        "负磅统计（今日负磅：{handicap} 磅）",
    ),
    (
        "racing.horse_form.handicap_stats.ge",
        "≥ 今日負磅：勝 {wins}／出賽 {played} 場｜勝出率 {rate}",
        "≥ today: W {wins} / Starts {played} | Win% {rate}",
        "≥ 今日负磅：胜 {wins}／出赛 {played} 场｜胜出率 {rate}",
    ),
    (
        "racing.horse_form.handicap_stats.le",
        "≤ 今日負磅：勝 {wins}／出賽 {played} 場｜勝出率 {rate}",
        "≤ today: W {wins} / Starts {played} | Win% {rate}",
        "≤ 今日负磅：胜 {wins}／出赛 {played} 场｜胜出率 {rate}",
    ),
    ("racing.horse_form.loading", "載入馬匹往績中…", "Loading horse form…", "加载马匹往绩中…"),
    ("racing.horse_form.empty", "沒有符合條件的往績", "No matching form records", "没有符合条件的往绩"),
    ("racing.horse_form.error", "馬匹往績載入失敗", "Failed to load horse form", "马匹往绩加载失败"),
    ("racing.horse_form.retry", "重試", "Retry", "重试"),
    ("racing.daily.summary.race_no", "場次", "Race", "场次"),
    ("racing.daily.summary.race_date", "賽日", "Race date", "赛日"),
    ("racing.daily.summary.post_time", "開跑時間", "Post time", "开跑时间"),
    ("racing.daily.summary.venue", "場地", "Venue", "场地"),
    ("racing.daily.summary.race_class", "班次", "Class", "班次"),
    ("racing.daily.summary.distance", "途程", "Distance", "途程"),
    ("racing.daily.summary.surface", "草地／泥地", "Turf / AWT", "草地／泥地"),
    ("racing.daily.summary.track", "賽道", "Track", "赛道"),
    ("racing.daily.summary.going", "場地狀況", "Going", "场地状况"),
    ("racing.daily.summary.event_name", "賽事", "Event", "赛事"),
    ("racing.daily.col.id", "記錄ID", "Record ID", "记录ID"),
    ("racing.daily.col.race_date", "賽日", "Race date", "赛日"),
    ("racing.daily.col.racecourse", "場地代碼", "Course code", "场地代码"),
    ("racing.daily.col.racecourse_name", "場地", "Racecourse", "场地"),
    ("racing.daily.col.race_no", "場次", "Race no.", "场次"),
    ("racing.daily.col.reserve", "後備", "Reserve", "后备"),
    ("racing.daily.col.horse_id", "馬匹編號", "Horse ID", "马匹编号"),
    ("racing.daily.col.horse_no", "馬號", "Horse no.", "马号"),
    ("racing.daily.col.horse_name", "馬名", "Horse name", "马名"),
    ("racing.daily.col.finish_pos", "名次", "Finish", "名次"),
    ("racing.daily.col.draw", "檔位", "Draw", "档位"),
    ("racing.daily.col.jockey", "騎師", "Jockey", "骑师"),
    ("racing.daily.col.trainer", "練馬師", "Trainer", "练马师"),
    ("racing.daily.col.handicap", "負磅", "Handicap", "负磅"),
    ("racing.daily.col.rating", "評分", "Rating", "评分"),
    ("racing.daily.col.horse_weight", "馬匹體重", "Horse weight", "马匹体重"),
    ("racing.daily.col.gear", "配備", "Gear", "配备"),
    ("racing.daily.col.predicted_odds", "預測賠率", "Predicted odds", "预测赔率"),
    ("racing.daily.col.immediate_odds", "即時賠率", "Immediate odds", "即时赔率"),
    ("racing.daily.col.odds_diff", "賠率差異", "Odds diff", "赔率差异"),
    ("racing.daily.col.weighted_win_rate", "加權總勝出率", "Weighted win rate", "加权总胜出率"),
    ("racing.daily.col.smoothed_weighted_rate", "平滑加權率", "Smoothed weighted rate", "平滑加权率"),
    ("racing.daily.col.same_distance_win_rate", "同程勝率", "Same-distance win rate", "同程胜率"),
    ("racing.daily.col.same_distance_place_rate", "同程位置率", "Same-distance place rate", "同程位置率"),
    ("racing.daily.col.draw_win_rate", "檔位勝出率", "Draw win rate", "档位胜出率"),
    ("racing.daily.col.draw_place_rate", "檔位上名率", "Draw place rate", "档位上名率"),
    ("racing.daily.col.attainment_rate", "達標率", "Attainment rate", "达标率"),
    ("racing.daily.class_drop.demoted", "降班", "Class demoted", "降班"),
    ("racing.daily.class_drop.drop_run", "降班跑", "Dropping in class", "降班跑"),
    ("racing.daily.class_drop.promoted", "升班", "Class promoted", "升班"),
    ("racing.daily.class_drop.step_up", "越級跑", "Stepping up", "越级跑"),
    ("racing.daily.col.event_name", "賽事名稱", "Event name", "赛事名称"),
    ("racing.daily.col.calendar_date", "日曆日期", "Calendar date", "日历日期"),
    ("racing.daily.col.weekday", "星期", "Weekday", "星期"),
    ("racing.daily.col.meeting_venue", "開會場地", "Meeting venue", "开会场地"),
    ("racing.daily.col.post_time", "開跑時間", "Post time", "开跑时间"),
    ("racing.daily.col.race_course_area", "跑道範圍", "Course area", "跑道范围"),
    ("racing.daily.col.track_name", "跑道", "Track", "跑道"),
    ("racing.daily.col.distance", "途程", "Distance", "途程"),
    ("racing.daily.col.prize_money", "獎金", "Prize money", "奖金"),
    ("racing.daily.col.rating_range", "評分範圍", "Rating range", "评分范围"),
    ("racing.daily.col.race_class", "班次", "Class", "班次"),
    ("racing.daily.col.desc.id", "記錄主鍵（racecard_starters.id）", "PK (racecard_starters.id)", "记录主键（racecard_starters.id）"),
    ("racing.daily.col.desc.race_date", "賽日（racecard_starters.race_date）", "Race date (racecard_starters.race_date)", "赛日（racecard_starters.race_date）"),
    ("racing.daily.col.desc.racecourse", "場地代碼 ST/HV/FC（racecard_starters.racecourse）", "Course code ST/HV/FC", "场地代码 ST/HV/FC"),
    ("racing.daily.col.desc.racecourse_name", "場地顯示名稱（由 racecourse 對應）", "Display name from racecourse code", "场地显示名称（由 racecourse 对应）"),
    ("racing.daily.col.desc.race_no", "場次（racecard_starters.race_no）", "Race no. (racecard_starters.race_no)", "场次（racecard_starters.race_no）"),
    ("racing.daily.col.desc.reserve", "後備（racecard_starters.後備）", "Reserve (racecard_starters)", "后备（racecard_starters.后备）"),
    ("racing.daily.col.desc.horse_id", "馬匹編號（racecard_starters.horse_id）", "Horse ID", "马匹编号"),
    ("racing.daily.col.desc.horse_no", "馬號（racecard_starters.馬號）", "Horse no.", "马号"),
    ("racing.daily.col.desc.horse_name", "馬名（racecard_starters.馬名）", "Horse name", "马名"),
    (
        "racing.daily.col.desc.finish_pos",
        "名次（racecard_starters.名次；自 race_records.finish_pos 回寫）",
        "Finish (racecard_starters.名次; from race_records.finish_pos)",
        "名次（racecard_starters.名次；自 race_records.finish_pos 回写）",
    ),
    ("racing.daily.col.desc.draw", "檔位（racecard_starters.檔位）", "Draw", "档位"),
    ("racing.daily.col.desc.jockey", "騎師（racecard_starters.騎師）", "Jockey", "骑师"),
    ("racing.daily.col.desc.trainer", "練馬師（racecard_starters.練馬師）", "Trainer", "练马师"),
    ("racing.daily.col.desc.handicap", "負磅（racecard_starters.負磅）", "Handicap", "负磅"),
    ("racing.daily.col.desc.rating", "評分（racecard_starters.評分）", "Rating", "评分"),
    ("racing.daily.col.desc.horse_weight", "馬匹體重（racecard_starters.馬匹體重）", "Horse weight", "马匹体重"),
    ("racing.daily.col.desc.gear", "配備（racecard_starters.配備）", "Gear", "配备"),
    ("racing.daily.col.desc.predicted_odds", "預測賠率（racecard_starters.預測賠率）", "Predicted odds", "预测赔率"),
    ("racing.daily.col.desc.immediate_odds", "即時賠率（racecard_starters.即時賠率）", "Immediate odds", "即时赔率"),
    ("racing.daily.col.desc.odds_diff", "賠率差異＝預測賠率−即時賠率（racecard_starters.賠率差異）", "Odds diff = predicted − live", "赔率差异＝预测赔率−即时赔率"),
    (
        "racing.daily.col.desc.weighted_win_rate",
        "加權總勝出率（racecard_starters.加權總勝出率；同程勝率×2＋同程位置率×1＋檔位勝出率×2＋檔位上名率×1；依今日馬場寫入 ST／HV／FC）",
        "Weighted win rate (same-distance win×2 + place×1 + draw win×2 + place×1; written for ST/HV/FC)",
        "加权总胜出率（同程胜率×2＋同程位置率×1＋档位胜出率×2＋档位上名率×1；依今日马场写入 ST／HV／FC）",
    ),
    (
        "racing.daily.col.desc.smoothed_weighted_rate",
        "平滑加權率（racecard_starters.平滑加權率；平滑後倍數加權再全場正規化至100；依今日馬場寫入 ST／HV／FC）",
        "Smoothed weighted rate (smoothed multipliers, field-normalized to 100; written for ST/HV/FC)",
        "平滑加权率（平滑后倍数加权再全场正规化至100；依今日马场写入 ST／HV／FC）",
    ),
    (
        "racing.daily.col.desc.same_distance_win_rate",
        "同程勝率（racecard_starters.同程勝率；今日馬場＋同途程勝出率百分比點；寫入 ST／HV／FC）",
        "Same-distance win rate (today venue + distance % points; written for ST/HV/FC)",
        "同程胜率（racecard_starters.同程胜率；今日马场＋同途程胜出率百分比点；写入 ST／HV／FC）",
    ),
    (
        "racing.daily.col.desc.same_distance_place_rate",
        "同程位置率（racecard_starters.同程位置率；今日馬場＋同途程前三名率百分比點；寫入 ST／HV／FC）",
        "Same-distance place rate (today venue + distance top-3 % points; written for ST/HV/FC)",
        "同程位置率（racecard_starters.同程位置率；今日马场＋同途程前三名率百分比点；写入 ST／HV／FC）",
    ),
    (
        "racing.daily.col.desc.draw_win_rate",
        "檔位勝出率（自 racing_draw_statistics.win_pct；馬場＋跑道＋欄杆＋途程＋檔位）",
        "Draw win % from racing_draw_statistics.win_pct (venue+track+rail+distance+draw)",
        "档位胜出率（自 racing_draw_statistics.win_pct；马场＋跑道＋栏杆＋途程＋档位）",
    ),
    (
        "racing.daily.col.desc.draw_place_rate",
        "檔位上名率（自 racing_draw_statistics.place_pct；馬場＋跑道＋欄杆＋途程＋檔位）",
        "Draw place % from racing_draw_statistics.place_pct (venue+track+rail+distance+draw)",
        "档位上名率（自 racing_draw_statistics.place_pct；马场＋跑道＋栏杆＋途程＋档位）",
    ),
    (
        "racing.daily.col.desc.attainment_rate",
        "達標率（racecard_starters.達標率；同場同程最多12場中完成時間≤當時標準時間的百分比點；寫入 ST／HV／FC）",
        "Attainment rate (same venue+distance ≤12 starts meeting seasonal standard; written for ST/HV/FC)",
        "达标率（同场同程最多12场中完成时间≤当时标准时间的百分比点；写入 ST／HV／FC）",
    ),
    ("racing.daily.col.desc.event_name", "賽事名稱（racecard_race_info.event_name）", "Event name (race_info)", "赛事名称"),
    ("racing.daily.col.desc.calendar_date", "日曆日期（racecard_race_info.calendar_date）", "Calendar date", "日历日期"),
    ("racing.daily.col.desc.weekday", "星期（racecard_race_info.weekday）", "Weekday", "星期"),
    ("racing.daily.col.desc.meeting_venue", "開會場地（racecard_race_info.meeting_venue）", "Meeting venue", "开会场地"),
    ("racing.daily.col.desc.post_time", "開跑時間（racecard_race_info.post_time）", "Post time", "开跑时间"),
    ("racing.daily.col.desc.race_course_area", "跑道範圍（racecard_race_info.race_course_area）", "Course area", "跑道范围"),
    ("racing.daily.col.desc.track_name", "跑道（racecard_race_info.track_name）", "Track", "跑道"),
    ("racing.daily.col.desc.distance", "途程（racecard_race_info.distance）", "Distance", "途程"),
    ("racing.daily.col.desc.prize_money", "獎金（racecard_race_info.prize_money）", "Prize money", "奖金"),
    ("racing.daily.col.desc.rating_range", "評分範圍（racecard_race_info.rating_range）", "Rating range", "评分范围"),
    ("racing.daily.col.desc.race_class", "班次（racecard_race_info.race_class）", "Class", "班次"),
    ("dashboard.title", "HPPV 資訊板", "HPPV Dashboard", "HPPV 资讯板"),
    (
        "dashboard.soccer_latest_title",
        "最新足球賽事",
        "Latest Football Matches",
        "最新足球赛事",
    ),
    (
        "dashboard.soccer_match_count",
        "場次：{n} 場",
        "Matches: {n}",
        "场次：{n} 场",
    ),
    (
        "dashboard.soccer_read_error",
        "足球賽事讀取失敗",
        "Failed to load football matches",
        "足球赛事读取失败",
    ),
    ("lang.zh_hant", "繁體中文", "Traditional Chinese", "繁体中文"),
    ("lang.en", "English", "English", "English"),
    ("lang.zh_hans", "簡體中文", "Simplified Chinese", "简体中文"),
    # Settings page
    ("settings.title", "系統設定", "System Settings", "系统设定"),
    ("settings.tab.interface_text", "介面文字", "Interface Text", "界面文字"),
    # Toolbar / common actions
    ("ui.search", "搜尋", "Search", "搜索"),
    ("ui.status", "狀態", "Status", "状态"),
    ("ui.status.all", "全部", "All", "全部"),
    ("ui.status.active", "生效", "Active", "生效"),
    ("ui.status.disabled", "失效", "Disabled", "失效"),
    ("ui.add", "＋新增", "+ Add", "＋新增"),
    ("ui.edit", "編輯", "Edit", "编辑"),
    ("ui.disable", "失效", "Disable", "失效"),
    ("ui.enable", "生效", "Enable", "生效"),
    ("ui.copy", "複製", "Copy", "复制"),
    ("ui.save", "儲存", "Save", "保存"),
    ("ui.cancel", "取消", "Cancel", "取消"),
    # Table columns
    ("translations.col.id", "識別編號", "ID", "识别编号"),
    ("translations.col.text_key", "文字鍵", "Text Key", "文字键"),
    ("translations.col.zh_hant", "繁體中文", "Traditional Chinese", "繁体中文"),
    ("translations.col.en", "英文", "English", "英文"),
    ("translations.col.zh_hans", "簡體中文", "Simplified Chinese", "简体中文"),
    ("translations.col.status", "狀態", "Status", "状态"),
    # Form labels / dialogs
    ("translations.dialog.add", "新增介面文字", "Add Interface Text", "新增界面文字"),
    ("translations.dialog.edit", "編輯介面文字", "Edit Interface Text", "编辑界面文字"),
    ("translations.dialog.copy", "複製介面文字", "Copy Interface Text", "复制界面文字"),
    ("translations.form.text_key", "文字鍵", "Text Key", "文字键"),
    ("translations.form.zh_hant", "繁體中文", "Traditional Chinese", "繁体中文"),
    ("translations.form.en", "英文", "English", "英文"),
    ("translations.form.zh_hans", "簡體中文", "Simplified Chinese", "简体中文"),
    # Messages
    ("translations.msg.saved", "已儲存", "Saved", "已保存"),
    ("translations.msg.cancelled", "已取消", "Cancelled", "已取消"),
    ("translations.msg.select_required", "請先選取一筆記錄", "Please select a record first", "请先选择一条记录"),
    ("translations.err.key_required", "文字鍵為必填", "Text key is required", "文字键为必填"),
    ("translations.err.key_duplicate", "文字鍵已存在", "Text key already exists", "文字键已存在"),
    ("translations.err.content_required", "三語內容均不可空白", "All language fields are required", "三语内容均不可空白"),
    ("translations.err.not_found", "找不到記錄", "Record not found", "找不到记录"),
    ("translations.empty", "沒有符合條件的記錄", "No matching records", "没有符合条件的记录"),
    # Soccer Phase I surfaces
    ("soccer.daily.title", "足球資訊", "Soccer Info", "足球资讯"),
    ("soccer.daily.under_construction", "功能建置中", "Under construction", "功能建设中"),
    # Soccer daily matches UI
    ("soccer.daily.prev_day", "前一天", "Previous day", "前一天"),
    ("soccer.daily.next_day", "後一天", "Next day", "后一天"),
    ("soccer.daily.date", "日期", "Date", "日期"),
    ("soccer.daily.update", "更新資料", "Update data", "更新数据"),
    ("soccer.daily.download_not_available", "下載功能尚未開放", "Download is not available yet", "下载功能尚未开放"),
    ("soccer.daily.sync_hint", "可於「下載資料」Tab 發送請求同步賽事", "Send a request in the Download Data tab to sync matches", "可在「下载数据」Tab 发送请求同步赛事"),
    ("soccer.daily.update_disabled_hint", "請使用「下載資料」Tab 的發送功能同步資料", "Use Send in the Download Data tab to sync data", "请使用「下载数据」Tab 的发送功能同步数据"),
    ("soccer.daily.col.date", "比賽日期", "Match Date", "比赛日期"),
    ("soccer.daily.col.time", "時間", "Time", "时间"),
    ("soccer.daily.col.match_code", "賽事編號", "Match No.", "赛事编号"),
    ("soccer.daily.col.icon", "圖示", "Icon", "图标"),
    ("soccer.daily.col.competition_code", "賽事代碼", "Comp. Code", "赛事代码"),
    ("soccer.daily.col.competition_name", "賽事名稱", "Competition", "赛事名称"),
    ("soccer.daily.col.home", "主隊", "Home", "主队"),
    ("soccer.daily.col.away", "客隊", "Away", "客队"),
    ("soccer.daily.team_badge_home", "主", "H", "主"),
    ("soccer.daily.team_badge_away", "客", "A", "客"),
    ("soccer.daily.vs", "對", "vs", "对"),
    ("soccer.daily.odds_group", "主客和", "1X2", "主客和"),
    ("soccer.daily.odds.home", "主勝", "Home", "主胜"),
    ("soccer.daily.odds.draw", "和", "Draw", "和"),
    ("soccer.daily.odds.away", "客勝", "Away", "客胜"),
    ("soccer.daily.empty", "此日期尚未有賽事資料", "No match data stored for this date yet", "此日期尚未有赛事数据"),
    (
        "soccer.daily.empty_filtered",
        "目前條件下沒有每日賽事；已處理賽果可到球賽往績查看。",
        "No daily matches for the current filters. Processed results are in Match History.",
        "目前条件下没有每日赛事；已处理赛果可到球赛往绩查看。",
    ),
    ("soccer.daily.loading", "載入每日賽事中…", "Loading daily matches…", "加载每日赛事中…"),
    ("soccer.daily.load_retry", "重試", "Retry", "重试"),
    ("soccer.daily.go_history", "前往球賽往績", "Open Match History", "前往球赛往绩"),
    ("soccer.daily.read_error", "賽事資料讀取失敗，請稍後重試", "Failed to load match data. Please try again later.", "赛事数据读取失败，请稍后重试"),
    ("soccer.daily.odds_disclaimer", "賠率為資料庫已存資料，非即時更新。", "Odds are stored database values, not live updates.", "赔率为数据库已存数据，非即时更新。"),
    ("soccer.daily.invalid_date", "日期格式無效，請使用 YYYY-MM-DD。", "Invalid date. Please use YYYY-MM-DD.", "日期格式无效，请使用 YYYY-MM-DD。"),
    ("soccer.daily.icon_alt", "足球", "Football", "足球"),
    # Match form (H2H / recent) panel
    ("soccer.match_form.title", "對賽往績", "Head-to-Head", "对赛往绩"),
    ("soccer.match_form.tooltip", "對賽往績", "Head-to-Head", "对赛往绩"),
    ("soccer.match_form.cutoff", "截至本場開賽前", "As of kickoff (exclusive)", "截至本场开赛前"),
    ("soccer.match_form.h2h", "近場雙方對賽", "Recent meetings", "近场双方对赛"),
    ("soccer.match_form.home_recent", "近場對賽", "Recent form", "近场对赛"),
    ("soccer.match_form.away_recent", "近場對賽", "Recent form", "近场对赛"),
    ("soccer.match_form.summary", "近場勝負統計", "Form summary", "近场胜负统计"),
    ("soccer.match_form.limit", "場數", "Matches", "场数"),
    ("soccer.match_form.same_competition", "同賽事", "Same competition", "同赛事"),
    ("soccer.match_form.same_venue", "同主客", "Same home/away", "同主客"),
    ("soccer.match_form.venue_all", "全部主客", "All venues", "全部主客"),
    ("soccer.match_form.venue_home", "主場", "Home", "主场"),
    ("soccer.match_form.venue_away", "客場", "Away", "客场"),
    ("soccer.match_form.col.date", "日期", "Date", "日期"),
    ("soccer.match_form.col.competition", "賽事", "Competition", "赛事"),
    ("soccer.match_form.col.home", "主隊", "Home", "主队"),
    ("soccer.match_form.col.away", "客隊", "Away", "客队"),
    ("soccer.match_form.col.ht", "半場", "HT", "半场"),
    ("soccer.match_form.col.ft", "全場", "FT", "全场"),
    ("soccer.match_form.col.opponent", "對手", "Opponent", "对手"),
    ("soccer.match_form.col.venue", "主客", "H/A", "主客"),
    ("soccer.match_form.col.score", "比分", "Score", "比分"),
    ("soccer.match_form.col.result", "賽果", "Result", "赛果"),
    ("soccer.match_form.wins", "勝", "W", "胜"),
    ("soccer.match_form.draws", "和", "D", "和"),
    ("soccer.match_form.losses", "負", "L", "负"),
    ("soccer.match_form.result.void", "失效", "Void", "失效"),
    ("soccer.match_form.result.unknown", "—", "—", "—"),
    ("soccer.match_form.goals_for", "入球", "GF", "入球"),
    ("soccer.match_form.goals_against", "失球", "GA", "失球"),
    ("soccer.match_form.valid_played", "有效", "Valid", "有效"),
    ("soccer.match_form.played_of", "／{total} 場", " / {total}", "／{total} 场"),
    ("soccer.match_form.loading", "載入對賽往績中…", "Loading head-to-head…", "加载对赛往绩中…"),
    ("soccer.match_form.empty", "沒有符合條件的往績", "No matching form records", "没有符合条件的往绩"),
    ("soccer.match_form.error", "對賽往績載入失敗", "Failed to load head-to-head", "对赛往绩加载失败"),
    ("soccer.match_form.retry", "重試", "Retry", "重试"),
    ("soccer.match_form.team_unresolved", "無法確認球隊", "Team could not be verified", "无法确认球队"),
    ("soccer.match_form.close", "收起", "Collapse", "收起"),
    # Soccer daily tabs / download UI
    ("soccer.daily.tab.matches", "每日賽事", "Daily Matches", "每日赛事"),
    ("soccer.daily.tab.history", "球賽往績", "Match History", "球赛往绩"),
    (
        "soccer.history.empty",
        "沒有符合條件的往績賽事",
        "No historical matches for this filter",
        "没有符合条件的往绩赛事",
    ),
    (
        "soccer.history.read_error",
        "往績資料讀取失敗，請稍後重試",
        "Failed to load match history. Please try again later.",
        "往绩数据读取失败，请稍后重试",
    ),
    (
        "soccer.history.hint",
        "資料來自 Footylogic 往績庫（唯讀），與每日賽事分開。",
        "Data is from the Footylogic history store (read-only), separate from Daily Matches.",
        "数据来自 Footylogic 往绩库（只读），与每日赛事分开。",
    ),
    (
        "soccer.history.search_placeholder",
        "搜尋賽事名稱、主隊或客隊…",
        "Search competition, home or away team…",
        "搜索赛事名称、主队或客队…",
    ),
    (
        "soccer.history.search_placeholder_prefix",
        "搜尋",
        "Search ",
        "搜索",
    ),
    (
        "soccer.history.search_fields_sep",
        "、",
        ", ",
        "、",
    ),
    (
        "soccer.history.search_fields_or",
        "或",
        " or ",
        "或",
    ),
    (
        "soccer.history.search_placeholder_suffix",
        "…",
        "…",
        "…",
    ),
    (
        "soccer.history.search_no_fields",
        "目前版面沒有可搜尋的文字欄位",
        "No searchable text columns in the current layout",
        "当前版面没有可搜索的文字栏位",
    ),
    (
        "soccer.history.search_rejected",
        "搜尋條件無效（目前版面沒有可搜尋的文字欄位）",
        "Search rejected: no searchable text columns in the current layout",
        "搜索条件无效（当前版面没有可搜索的文字栏位）",
    ),
    (
        "soccer.history.search_op.label",
        "條件",
        "Condition",
        "条件",
    ),
    (
        "soccer.history.search_op.approx",
        "近似",
        "Approximate",
        "近似",
    ),
    (
        "soccer.history.search_op.eq",
        "等於",
        "Equals",
        "等于",
    ),
    (
        "soccer.history.search_op.ne",
        "不等於",
        "Not equal",
        "不等于",
    ),
    (
        "soccer.history.search_op.contains",
        "包含",
        "Contains",
        "包含",
    ),
    (
        "soccer.history.search_op.not_contains",
        "不包含",
        "Does not contain",
        "不包含",
    ),
    (
        "soccer.history.search_op.starts",
        "開頭是",
        "Starts with",
        "开头是",
    ),
    (
        "soccer.history.search_op.ends",
        "結尾是",
        "Ends with",
        "结尾是",
    ),
    # Hidden operators — kept for future UI; not rendered yet.
    (
        "soccer.history.search_op.gt",
        "大於",
        "Greater than",
        "大于",
    ),
    (
        "soccer.history.search_op.gte",
        "大於等於",
        "Greater than or equal",
        "大于等于",
    ),
    (
        "soccer.history.search_op.lt",
        "小於",
        "Less than",
        "小于",
    ),
    (
        "soccer.history.search_op.lte",
        "小於等於",
        "Less than or equal",
        "小于等于",
    ),
    (
        "soccer.history.search_op.between",
        "介乎",
        "Between",
        "介于",
    ),
    (
        "soccer.history.search_op.empty",
        "為空",
        "Is empty",
        "为空",
    ),
    (
        "soccer.history.search_op.not_empty",
        "不為空",
        "Is not empty",
        "不为空",
    ),
    (
        "soccer.history.pager.status",
        "目前頁 / 總頁數",
        "Current page / total pages",
        "当前页 / 总页数",
    ),
    (
        "soccer.history.pager.records",
        "（{n} 筆）",
        "({n} Records)",
        "（{n} 条）",
    ),
    (
        "soccer.history.pager.nav",
        "往績列表分頁",
        "History list pagination",
        "往绩列表分页",
    ),
    (
        "soccer.history.pager.first",
        "第一頁",
        "First page",
        "第一页",
    ),
    (
        "soccer.history.pager.prev",
        "上一頁",
        "Previous page",
        "上一页",
    ),
    (
        "soccer.history.pager.next",
        "下一頁",
        "Next page",
        "下一页",
    ),
    (
        "soccer.history.pager.last",
        "最後一頁",
        "Last page",
        "最后一页",
    ),
    (
        "soccer.history.layout.mode_title",
        "球賽往績 — 版面設定",
        "Match History — Layout Settings",
        "球赛往绩 — 版面设置",
    ),
    (
        "soccer.history.layout.table_name_value",
        "球賽往績",
        "Match History",
        "球赛往绩",
    ),
    # Match History column labels (schema keys; presence of columns is catalog-driven).
    ("soccer.history.col.match_date", "比賽日期", "Match Date", "比赛日期"),
    ("soccer.history.col.kickoff_hhmm", "開賽時間", "Kick-off", "开赛时间"),
    ("soccer.history.col.competition_name", "賽事名稱", "Competition", "赛事名称"),
    ("soccer.history.col.home_team", "主隊", "Home", "主队"),
    ("soccer.history.col.away_team", "客隊", "Away", "客队"),
    ("soccer.history.col.score_ht", "半場", "HT", "半场"),
    ("soccer.history.col.score_ft", "全場", "FT", "全场"),
    ("soccer.history.col.source_key", "來源鍵", "Source Key", "来源键"),
    ("soccer.history.col.source", "資料來源", "Source", "数据来源"),
    ("soccer.history.col.competition_id", "賽事 ID", "Competition ID", "赛事 ID"),
    ("soccer.history.col.season_id", "球季 ID", "Season ID", "球季 ID"),
    ("soccer.history.col.month", "月份", "Month", "月份"),
    ("soccer.history.col.kickoff_utc", "開賽時間（UTC）", "Kick-off (UTC)", "开赛时间（UTC）"),
    ("soccer.history.col.has_score", "已有比分", "Has Score", "已有比分"),
    ("soccer.history.col.score_complete", "比分完整", "Score Complete", "比分完整"),
    (
        "soccer.history.col.result_confirm_status",
        "賽果確認狀態",
        "Result Confirm Status",
        "赛果确认状态",
    ),
    ("soccer.history.col.event_json", "事件 JSON", "Event JSON", "事件 JSON"),
    (
        "soccer.history.col.source_last_updated",
        "來源最後更新",
        "Source Last Updated",
        "来源最后更新",
    ),
    ("soccer.history.col.created_at", "建立時間", "Created At", "建立时间"),
    ("soccer.history.col.updated_at", "更新時間", "Updated At", "更新时间"),
    ("soccer.history.col.score_2h_home", "下半場主隊", "2H Home", "下半场主队"),
    ("soccer.history.col.score_2h_away", "下半場客隊", "2H Away", "下半场客队"),
    ("soccer.history.col.score_et_home", "加時主隊", "ET Home", "加时主队"),
    ("soccer.history.col.score_et_away", "加時客隊", "ET Away", "加时客队"),
    ("soccer.history.col.score_pens_home", "互射主隊", "Pens Home", "互射主队"),
    ("soccer.history.col.score_pens_away", "互射客隊", "Pens Away", "互射客队"),
    ("soccer.history.col.final_odds_home", "終盤主勝", "Final Odds Home", "终盘主胜"),
    ("soccer.history.col.final_odds_draw", "終盤和局", "Final Odds Draw", "终盘和局"),
    ("soccer.history.col.final_odds_away", "終盤客勝", "Final Odds Away", "终盘客胜"),
    (
        "soccer.history.col.final_odds_timestamp",
        "終盤時間戳",
        "Final Odds Timestamp",
        "终盘时间戳",
    ),
    (
        "soccer.history.col.final_odds_source",
        "終盤來源",
        "Final Odds Source",
        "终盘来源",
    ),
    # Match History column descriptions
    (
        "soccer.history.col.desc.match_date",
        "比賽日期（footylogic_matches.match_date_hkt）",
        "Match date (footylogic_matches.match_date_hkt)",
        "比赛日期（footylogic_matches.match_date_hkt）",
    ),
    (
        "soccer.history.col.desc.kickoff_hhmm",
        "開賽時間（HKT HH:mm，來自 kickoff_hkt）",
        "Kick-off time (HKT HH:mm from kickoff_hkt)",
        "开赛时间（HKT HH:mm，来自 kickoff_hkt）",
    ),
    (
        "soccer.history.col.desc.competition_name",
        "賽事名稱；缺值顯示 competition_id",
        "Competition name; falls back to competition_id",
        "赛事名称；缺值显示 competition_id",
    ),
    (
        "soccer.history.col.desc.home_team",
        "主隊名稱；缺值顯示 home_team_id",
        "Home team name; falls back to home_team_id",
        "主队名称；缺值显示 home_team_id",
    ),
    (
        "soccer.history.col.desc.away_team",
        "客隊名稱；缺值顯示 away_team_id",
        "Away team name; falls back to away_team_id",
        "客队名称；缺值显示 away_team_id",
    ),
    (
        "soccer.history.col.desc.score_ht",
        "上半場比分（組合顯示）",
        "Half-time score (combined display)",
        "上半场比分（组合显示）",
    ),
    (
        "soccer.history.col.desc.score_ft",
        "全場比分（組合顯示）",
        "Full-time score (combined display)",
        "全场比分（组合显示）",
    ),
    (
        "soccer.history.col.desc.source_key",
        "往績列唯一鍵（來源系統識別）",
        "Unique history row key from the source system",
        "往绩行唯一键（来源系统识别）",
    ),
    (
        "soccer.history.col.desc.source",
        "資料來源標記（例如 footylogic）",
        "Data source marker (e.g. footylogic)",
        "数据来源标记（例如 footylogic）",
    ),
    (
        "soccer.history.col.desc.competition_id",
        "賽事編號（來源 competitionId）",
        "Competition id from source competitionId",
        "赛事编号（来源 competitionId）",
    ),
    (
        "soccer.history.col.desc.season_id",
        "球季編號（來源 seasonId）",
        "Season id from source seasonId",
        "球季编号（来源 seasonId）",
    ),
    (
        "soccer.history.col.desc.month",
        "歸檔月份鍵（YYYY-MM，用於增量下載）",
        "Archive month key (YYYY-MM) used for incremental download",
        "归档月份键（YYYY-MM，用于增量下载）",
    ),
    (
        "soccer.history.col.desc.kickoff_utc",
        "開賽時間（UTC ISO 字串）",
        "Kick-off time as UTC ISO string",
        "开赛时间（UTC ISO 字符串）",
    ),
    (
        "soccer.history.col.desc.has_score",
        "是否已寫入任何比分欄位",
        "Whether any score fields are present",
        "是否已写入任何比分字段",
    ),
    (
        "soccer.history.col.desc.score_complete",
        "比分是否被視為完整可顯示",
        "Whether the score is treated as complete for display",
        "比分是否被视为完整可显示",
    ),
    (
        "soccer.history.col.desc.result_confirm_status",
        "賽果確認／衍生狀態代碼",
        "Result confirmation / derivation status code",
        "赛果确认／衍生状态代码",
    ),
    (
        "soccer.history.col.desc.event_json",
        "原始事件 JSON（體積大，預設隱藏）",
        "Raw event JSON (large; hidden by default)",
        "原始事件 JSON（体积大，默认隐藏）",
    ),
    (
        "soccer.history.col.desc.source_last_updated",
        "來源端最後更新時間",
        "Last update time reported by the source",
        "来源端最后更新时间",
    ),
    (
        "soccer.history.col.desc.created_at",
        "本列寫入本地庫的時間",
        "When this row was first written locally",
        "本行写入本地库的时间",
    ),
    (
        "soccer.history.col.desc.updated_at",
        "本列最近更新時間",
        "When this row was last updated locally",
        "本行最近更新时间",
    ),
    (
        "soccer.history.col.desc.score_2h_home",
        "下半場主隊進球（衍生／來源欄）",
        "Second-half home goals (derived or source)",
        "下半场主队进球（衍生／来源字段）",
    ),
    (
        "soccer.history.col.desc.score_2h_away",
        "下半場客隊進球（衍生／來源欄）",
        "Second-half away goals (derived or source)",
        "下半场客队进球（衍生／来源字段）",
    ),
    (
        "soccer.history.col.desc.score_et_home",
        "加時賽主隊進球",
        "Extra-time home goals",
        "加时赛主队进球",
    ),
    (
        "soccer.history.col.desc.score_et_away",
        "加時賽客隊進球",
        "Extra-time away goals",
        "加时赛客队进球",
    ),
    (
        "soccer.history.col.desc.score_pens_home",
        "互射十二碼主隊進球",
        "Penalty-shootout home goals",
        "互射十二码主队进球",
    ),
    (
        "soccer.history.col.desc.score_pens_away",
        "互射十二碼客隊進球",
        "Penalty-shootout away goals",
        "互射十二码客队进球",
    ),
    (
        "soccer.history.col.desc.final_odds_home",
        "終盤主勝賠率",
        "Final home win odds",
        "终盘主胜赔率",
    ),
    (
        "soccer.history.col.desc.final_odds_draw",
        "終盤和局賠率",
        "Final draw odds",
        "终盘和局赔率",
    ),
    (
        "soccer.history.col.desc.final_odds_away",
        "終盤客勝賠率",
        "Final away win odds",
        "终盘客胜赔率",
    ),
    (
        "soccer.history.col.desc.final_odds_timestamp",
        "終盤賠率時間戳",
        "Timestamp of the final odds snapshot",
        "终盘赔率时间戳",
    ),
    (
        "soccer.history.col.desc.final_odds_source",
        "終盤賠率來源標記",
        "Source marker for the final odds snapshot",
        "终盘赔率来源标记",
    ),
    (
        "soccer.history.layout.sort_unsupported",
        "此欄位不支援排序",
        "Sort is not supported for this column",
        "此栏位不支持排序",
    ),
    ("soccer.history.export.tip", "匯出資料", "Export data", "导出数据"),
    ("soccer.daily.export.tip", "匯出資料", "Export data", "导出数据"),
    (
        "soccer.daily.export.title",
        "每日賽事 — 匯出資料",
        "Daily Matches — Export Data",
        "每日赛事 — 导出数据",
    ),
    (
        "soccer.history.export.title",
        "球賽往績 — 匯出資料",
        "Match History — Export Data",
        "球赛往绩 — 导出数据",
    ),
    (
        "soccer.history.export.output_path",
        "輸出路徑",
        "Output path",
        "输出路径",
    ),
    (
        "soccer.history.export.path_unselected",
        "尚未選擇儲存位置",
        "No save location selected",
        "尚未选择保存位置",
    ),
    (
        "soccer.history.export.path_selected",
        "已選擇本機儲存位置",
        "Local save location selected",
        "已选择本机保存位置",
    ),
    (
        "soccer.history.export.path_hint",
        "完整路徑請在系統「另存新檔」視窗確認。",
        "Confirm the full path in the system Save As dialog.",
        "完整路径请在系统“另存为”窗口确认。",
    ),
    (
        "soccer.history.export.path_need_reselect",
        "檔名或格式已變更，請重新瀏覽選擇儲存位置。",
        "File name or type changed. Please browse again to choose the save location.",
        "文件名或格式已变更，请重新浏览选择保存位置。",
    ),
    (
        "soccer.history.export.path_required",
        "請先按「瀏覽」選擇本機儲存位置。",
        "Please click Browse first to choose a local save location.",
        "请先按“浏览”选择本机保存位置。",
    ),
    (
        "soccer.history.export.ext_mismatch",
        "另存檔名的副檔名與所選檔案類型不符，請重新瀏覽選擇。",
        "The saved file extension does not match the selected file type. Please browse again.",
        "另存文件名的扩展名与所选文件类型不符，请重新浏览选择。",
    ),
    (
        "soccer.history.export.filename",
        "輸出檔案名稱",
        "Output file name",
        "输出文件名称",
    ),
    ("soccer.history.export.file_type", "檔案類型", "File type", "文件类型"),
    ("soccer.history.export.browse", "瀏覽", "Browse", "浏览"),
    (
        "soccer.history.export.browse_tip",
        "選擇本機儲存位置",
        "Choose local save location",
        "选择本机保存位置",
    ),
    (
        "soccer.history.export.confirm_tip",
        "確定匯出",
        "Confirm export",
        "确定导出",
    ),
    (
        "soccer.history.export.leave_tip",
        "離開",
        "Leave",
        "离开",
    ),
    (
        "soccer.history.export.csv_width_note",
        "CSV 無法保存欄寬或視覺格式；仍會輸出目前顯示欄位、欄位次序及資料排序。",
        "CSV cannot preserve column widths or visual formatting; visible columns, column order and data sort are still applied.",
        "CSV 无法保存栏宽或视觉格式；仍会输出目前显示字段、字段次序及数据排序。",
    ),
    (
        "soccer.history.export.picker_unsupported",
        "此瀏覽器不支援選擇本機儲存位置（需要 File System Access API）。請改用支援的瀏覽器（例如最新版 Chrome 或 Edge）。",
        "This browser cannot choose a local save location (File System Access API required). Please use a supported browser such as the latest Chrome or Edge.",
        "此浏览器不支持选择本机保存位置（需要 File System Access API）。请改用支持的浏览器（例如最新版 Chrome 或 Edge）。",
    ),
    (
        "soccer.history.export.busy",
        "匯出進行中…",
        "Export in progress…",
        "导出进行中…",
    ),
    (
        "soccer.history.export.done",
        "匯出完成。",
        "Export completed.",
        "导出完成。",
    ),
    (
        "soccer.history.export.failed",
        "匯出失敗",
        "Export failed",
        "导出失败",
    ),
    (
        "soccer.history.export.filename_blank",
        "檔案名稱不可空白。",
        "File name cannot be blank.",
        "文件名称不可空白。",
    ),
    (
        "soccer.history.export.filename_illegal",
        "檔案名稱含有不合法字元，請修正後再試。",
        "File name contains illegal characters. Please correct it and try again.",
        "文件名称含有不合法字符，请修正后再试。",
    ),
    (
        "soccer.history.export.jpeg_too_large",
        "資料量超出單張 JPEG 可匯出範圍，請縮小搜尋／篩選範圍，或改用 XLSX／CSV／PDF。",
        "The result set exceeds what a single JPEG can export. Narrow the search/filter, or use XLSX/CSV/PDF instead.",
        "数据量超出单张 JPEG 可导出范围，请缩小搜索／筛选范围，或改用 XLSX／CSV／PDF。",
    ),
    (
        "soccer.history.export.pdf_columns_too_wide",
        "顯示欄位過闊，無法以可讀尺寸匯出 PDF，請減少顯示欄位、調整欄寬，或改用 XLSX。",
        "Visible columns are too wide for a readable PDF. Hide some columns, adjust widths, or use XLSX instead.",
        "显示字段过宽，无法以可读尺寸导出 PDF，请减少显示字段、调整栏宽，或改用 XLSX。",
    ),
    (
        "soccer.history.export.no_visible_columns",
        "目前沒有顯示中的欄位可匯出。",
        "There are no visible columns to export.",
        "目前没有显示中的字段可导出。",
    ),
    (
        "soccer.history.export.read_error",
        "讀取往績資料失敗，請稍後重試。",
        "Failed to read history data. Please try again later.",
        "读取往绩数据失败，请稍后重试。",
    ),
    (
        "soccer.history.export.write_error",
        "寫入本機檔案失敗。",
        "Failed to write the local file.",
        "写入本机文件失败。",
    ),
    (
        "soccer.history.export.picker_cancel",
        "已取消選擇儲存位置。",
        "Save location selection cancelled.",
        "已取消选择保存位置。",
    ),
    ("soccer.daily.tab.download", "下載資料", "Download Data", "下载数据"),
    ("soccer.daily.tab.tasks", "任務", "Tasks", "任务"),
    # Button label on Daily Matches toolbar (not a top-level tab).
    ("soccer.daily.tab.layout", "版面設定", "Layout", "版面设定"),
    ("soccer.daily.task.update_odds", "更新賠率", "Update odds", "更新赔率"),
    ("soccer.daily.task.update_matches", "更新賽事", "Update matches", "更新赛事"),
    ("soccer.daily.task.update_results", "更新賽果", "Update results", "更新赛果"),
    ("soccer.daily.task.last_updated", "上次更新", "Last updated", "上次更新"),
    ("soccer.daily.task.next_update", "下次更新", "Next update", "下次更新"),
    ("soccer.daily.task.not_scheduled", "尚未排程", "Not scheduled", "尚未排程"),
    ("download.option.overwrite", "是否更新", "Overwrite existing", "是否更新"),
    ("soccer.daily.task.unit.mins", "mins", "mins", "mins"),
    ("soccer.daily.task.unit.hour", "hour", "hour", "hour"),
    ("soccer.daily.task.unit.day", "day", "day", "day"),
    (
        "soccer.daily.task.status.idle",
        "待機",
        "Idle",
        "待机",
    ),
    (
        "soccer.daily.task.status.running",
        "執行中",
        "Running",
        "执行中",
    ),
    (
        "soccer.daily.task.status.success",
        "成功",
        "Success",
        "成功",
    ),
    (
        "soccer.daily.task.status.failed",
        "失敗",
        "Failed",
        "失败",
    ),
    (
        "soccer.daily.task.status.skipped",
        "已跳過",
        "Skipped",
        "已跳过",
    ),
    (
        "soccer.daily.task.save_ok",
        "任務設定已保存。",
        "Task settings saved.",
        "任务设定已保存。",
    ),
    (
        "soccer.daily.task.save_failed",
        "任務設定保存失敗。",
        "Failed to save task settings.",
        "任务设定保存失败。",
    ),
    (
        "soccer.daily.task.scope_note",
        "更新賽事重用 matches_and_odds（來源預設窗口、endIndex=40 切片），非完整球賽下載；不含正式賽果。",
        "Update matches reuses matches_and_odds (source default window, endIndex=40 slice); not a full catalog download; official results excluded.",
        "更新赛事重用 matches_and_odds（来源默认窗口、endIndex=40 切片），非完整球赛下载；不含正式赛果。",
    ),
    (
        "soccer.daily.task.odds_scope_note",
        "更新賠率重用 update_odds_and_results／matches_and_odds.json（endIndex=40）；只更新資料庫既有賽事的 HAD；開場後（now≥kickoff_at）仍下載但不寫入賠率；不新增球賽、不改基本欄位、不含正式賽果。",
        "Update odds reuses update_odds_and_results / matches_and_odds.json (endIndex=40); HAD only on existing DB matches; after kickoff (now≥kickoff_at) still downloads but does not write odds; no INSERT, no basic-field overwrite, no official results.",
        "更新赔率重用 update_odds_and_results／matches_and_odds.json（endIndex=40）；只更新数据库既有赛事的 HAD；开场后（now≥kickoff_at）仍下载但不写入赔率；不新增球赛、不改基本字段、不含正式赛果。",
    ),
    (
        "soccer.daily.task.results_scope_note",
        "更新賽果重用 match_results；日期窗為每日賽事 MIN/MAX match_date（不完整則按日切塊）。已確認 FT 或 status=MATCHVOIDED 寫入往績（source=hkjc）並把賽果寫回 soccer_daily（保留列、不寫墓碑）；僅 HT／未確認 FT 不寫往績完場。失效場半／全場顯示「失效」。",
        "Update results reuses match_results; date window = daily MIN/MAX match_date (day-chunk if incomplete). Confirmed FT or MATCHVOIDED writes history (source=hkjc) and updates soccer_daily in place (retain row, no tombstone); HT-only / unconfirmed FT does not finish. Voided HT/FT show as Void.",
        "更新赛果重用 match_results；日期窗为每日赛事 MIN/MAX match_date（不完整则按日切块）。已确认 FT 或 status=MATCHVOIDED 写入往绩（source=hkjc）并把赛果写回 soccer_daily（保留列、不写墓碑）；仅 HT／未确认 FT 不写往绩完场。失效场半／全场显示「失效」。",
    ),
    (
        "soccer.history.score.void",
        "失效",
        "Void",
        "失效",
    ),
    (
        "soccer.daily.task.single_process_note",
        "排程僅支援單程序 Web；多 worker 環境尚未具備跨程序防重複。各任務共用程序內下載／入庫鎖以串列執行。",
        "Scheduler supports single-process Web only; multi-worker duplicate prevention is not available. Tasks share an in-process download/ingest lock and run serially.",
        "排程仅支持单进程 Web；多 worker 环境尚未具备跨进程防重复。各任务共用进程内下载／入库锁以串行执行。",
    ),
    ("soccer.daily.request_type", "請求類型", "Request type", "请求类型"),
    ("soccer.daily.request_type.matches_odds", "下載賽事及賠率", "Download matches and odds", "下载赛事及赔率"),
    ("soccer.daily.request_type.update_odds_results", "更新賠率及賽果", "Update odds and results", "更新赔率及赛果"),
    ("soccer.daily.request_type.match_results", "下載正式賽果", "Download official results", "下载正式赛果"),
    (
        "soccer.daily.request_type.match_results_by_year",
        "下載往績（FootyLogic 按年）",
        "Download history (FootyLogic by year)",
        "下载往绩（FootyLogic 按年）",
    ),
    (
        "soccer.daily.history_year.source",
        "來源：FootyLogic（聯賽／盃賽／其他；與 HKJC 可靠重覆則 skip，不覆蓋）",
        "Source: FootyLogic (league/cup/other; reliable HKJC duplicates are skipped, never overlaid)",
        "来源：FootyLogic（联赛／杯赛／其他；与 HKJC 可靠重复则 skip，不覆盖）",
    ),
    ("soccer.daily.history_year.year_label", "年份", "Year", "年份"),
    ("soccer.daily.history_year.start", "開始下載往績", "Start history download", "开始下载往绩"),
    ("soccer.daily.history_year.resume", "續跑／重試失敗項", "Resume / retry failures", "续跑／重试失败项"),
    ("soccer.daily.history_year.refresh", "重新整理狀態", "Refresh status", "重新整理状态"),
    (
        "soccer.daily.history_year.hint",
        "此入口以 FootyLogic 為準下載全年聯賽、盃賽及其他賽事；與 HKJC 可靠重覆的場次會 skip（不寫入／不更新／不覆蓋）。每日賽事／賽果仍走 HKJC。",
        "Downloads full-year FootyLogic league/cup/other fixtures. Reliable HKJC duplicates are skipped (no insert/update/overlay). Daily matches/results stay on HKJC.",
        "此入口以 FootyLogic 为准下载全年联赛、杯赛及其他赛事；与 HKJC 可靠重复的场次会 skip（不写入／不更新／不覆盖）。每日赛事／赛果仍走 HKJC。",
    ),
    ("soccer.daily.history_year.status.not_started", "未開始", "Not started", "未开始"),
    ("soccer.daily.history_year.status.loading", "載入中", "Loading", "载入中"),
    ("soccer.daily.history_year.status.success", "成功", "Success", "成功"),
    ("soccer.daily.history_year.status.partial_success", "部分成功", "Partial success", "部分成功"),
    ("soccer.daily.history_year.status.failed", "失敗", "Failed", "失败"),
    ("soccer.daily.history_year.invalid_year", "年份無效", "Invalid year", "年份无效"),
    ("soccer.daily.history_year.already_running", "已有往績下載進行中", "A history download is already running", "已有往绩下载进行中"),
    ("soccer.daily.history_year.start_failed", "無法啟動往績下載", "Failed to start history download", "无法启动往绩下载"),
    ("soccer.daily.ingest_date_range", "日期範圍", "Date range", "日期范围"),
    ("soccer.daily.ingest_completeness_full", "完整性：全量（endIndex=0 且數量相符）", "Completeness: full (endIndex=0 and counts match)", "完整性：全量（endIndex=0 且数量相符）"),
    ("soccer.daily.ingest_completeness_page", "完整性：分頁結果（不可視為全年／全範圍已齊）", "Completeness: paged result (not a full-range download)", "完整性：分页结果（不可视为全年／全范围已齐）"),
    ("soccer.daily.ingest_completeness_incomplete", "完整性：不完整或驗證失敗", "Completeness: incomplete or validation failed", "完整性：不完整或验证失败"),
    ("soccer.daily.ingest_range_hint", "範圍過大可能逾時或截斷；請縮短 startDate／endDate 後再送出（本系統不會自動分段）。", "Large ranges may time out or truncate; shorten startDate/endDate and resend (no automatic splitting).", "范围过大可能超时或截断；请缩短 startDate／endDate 后再送出（本系统不会自动分段）。"),
    ("soccer.daily.ingest_range_hint_match_results", "日期請在 Request 的 startDate／endDate 修改；送出後若整段不完整會按日切塊重抓。自動任務仍只用每日表待處理日期範圍。", "Edit startDate/endDate in the Request box; incomplete windows are re-fetched day by day. The auto task still uses pending daily-table dates only.", "日期请在 Request 的 startDate／endDate 修改；送出后若整段不完整会按日切块重抓。自动任务仍只用每日表待处理日期范围。"),
    ("soccer.daily.ingest_download_vs_saved", "來源下載筆數／成功入庫場數", "Source rows downloaded / matches saved", "来源下载笔数／成功入库场数"),
    ("soccer.daily.download_section", "下載結果", "Download result", "下载结果"),
    ("soccer.daily.download_success", "下載成功", "Download succeeded", "下载成功"),
    ("soccer.daily.download_failed", "下載失敗", "Download failed", "下载失败"),
    ("soccer.daily.ingest_history_section", "往績入庫結果", "History ingest result", "往绩入库结果"),
    ("soccer.daily.ingest_history_success", "往績入庫成功", "History ingest succeeded", "往绩入库成功"),
    ("soccer.daily.ingest_history_no_change", "沒有往績資料變動（0 筆新增／更新）", "No history rows changed (0 inserted/updated)", "没有往绩资料变动（0 笔新增／更新）"),
    ("soccer.daily.ingest_daily_deleted", "每日已刪除", "Daily rows deleted", "每日已删除"),
    ("soccer.daily.ingest_daily_updated", "每日已更新", "Daily rows updated", "每日已更新"),
    ("soccer.daily.ingest_skipped_no_kickoff", "缺有效開賽時間（已跳過）", "Missing valid kick-off time (skipped)", "缺有效开赛时间（已跳过）"),
    ("soccer.daily.ingest_history_updated", "往績更新", "History updated", "往绩更新"),
    ("soccer.daily.ingest_fetch_mode", "下載模式", "Fetch mode", "下载模式"),
    ("soccer.daily.filter.all_matches", "所有賽事", "All Matches", "所有赛事"),
    (
        "soccer.daily.filter.hide_finished",
        "隱藏完場賽事",
        "Hide Finished Matches",
        "隐藏完场赛事",
    ),
    ("soccer.daily.result.void_mark", "球賽無效", "Match void", "球赛无效"),
    ("soccer.daily.result.not_connected", "賽果資料尚未接入", "Match results are not connected yet", "赛果数据尚未接入"),
    ("soccer.daily.result.ht", "上半場", "1st half", "上半场"),
    ("soccer.daily.result.2h", "下半場", "2nd half", "下半场"),
    ("soccer.daily.result.ft", "全場", "Full time", "全场"),
    ("soccer.daily.result.et", "加時", "Extra time", "加时"),
    ("soccer.daily.result.pen", "十二碼", "Penalties", "十二码"),
    ("soccer.daily.col.ht", "上半場", "1st half", "上半场"),
    ("soccer.daily.col.2h", "下半場", "2nd half", "下半场"),
    ("soccer.daily.col.ft", "全場", "Full time", "全场"),
    ("soccer.daily.col.pen", "十二碼", "Penalties", "十二码"),
    ("soccer.daily.col.et", "加時", "Extra time", "加时"),
    ("soccer.daily.col.result_status", "賽果狀態", "Result status", "赛果状态"),
    ("soccer.daily.col.pred_home_odds", "預測主勝賠率", "Predicted Home Odds", "预测主胜赔率"),
    ("soccer.daily.col.pred_draw_odds", "預測和局賠率", "Predicted Draw Odds", "预测和局赔率"),
    ("soccer.daily.col.pred_away_odds", "預測客勝賠率", "Predicted Away Odds", "预测客胜赔率"),
    ("soccer.daily.col.home_odds_diff", "主勝賠率差異", "Home Odds Diff", "主胜赔率差异"),
    ("soccer.daily.col.draw_odds_diff", "和局賠率差異", "Draw Odds Diff", "和局赔率差异"),
    ("soccer.daily.col.away_odds_diff", "客勝賠率差異", "Away Odds Diff", "客胜赔率差异"),
    ("soccer.daily.col.half_time_result", "半場賽果", "Half-time result", "半场赛果"),
    ("soccer.daily.col.final_result", "全場賽果", "Full-time result", "全场赛果"),
    ("soccer.daily.col.desc.match_date", "比賽日期（每場 soccer_daily.match_date）", "Match date (per-row soccer_daily.match_date)", "比赛日期（每场 soccer_daily.match_date）"),
    ("soccer.daily.col.desc.kickoff_hhmm", "開賽時間（香港）", "Kick-off time (HKT)", "开赛时间（香港）"),
    ("soccer.daily.col.desc.match_code", "賽事編號", "Match code", "赛事编号"),
    ("soccer.daily.col.desc.icon", "足球圖示", "Football icon", "足球图标"),
    ("soccer.daily.col.desc.competition_code", "賽事代碼", "Competition code", "赛事代码"),
    ("soccer.daily.col.desc.competition_name_zh", "賽事名稱", "Competition name", "赛事名称"),
    ("soccer.daily.col.desc.home_team", "主隊", "Home team", "主队"),
    ("soccer.daily.col.desc.away_team", "客隊", "Away team", "客队"),
    ("soccer.daily.col.desc.home_odds", "主勝賠率", "Home odds", "主胜赔率"),
    ("soccer.daily.col.desc.draw_odds", "和局賠率", "Draw odds", "和局赔率"),
    ("soccer.daily.col.desc.away_odds", "客勝賠率", "Away odds", "客胜赔率"),
    ("soccer.daily.col.desc.pred_home_odds", "預測主勝賠率（泊松模型；場數不足為空）", "Predicted home win odds (Poisson; empty if form too short)", "预测主胜赔率（泊松模型；场数不足为空）"),
    ("soccer.daily.col.desc.pred_draw_odds", "預測和局賠率（泊松模型；場數不足為空）", "Predicted draw odds (Poisson; empty if form too short)", "预测和局赔率（泊松模型；场数不足为空）"),
    ("soccer.daily.col.desc.pred_away_odds", "預測客勝賠率（泊松模型；場數不足為空）", "Predicted away win odds (Poisson; empty if form too short)", "预测客胜赔率（泊松模型；场数不足为空）"),
    ("soccer.daily.col.desc.home_odds_diff", "主勝賠率差異＝預測−即時", "Home odds diff = predicted − live", "主胜赔率差异＝预测−即时"),
    ("soccer.daily.col.desc.draw_odds_diff", "和局賠率差異＝預測−即時", "Draw odds diff = predicted − live", "和局赔率差异＝预测−即时"),
    ("soccer.daily.col.desc.away_odds_diff", "客勝賠率差異＝預測−即時", "Away odds diff = predicted − live", "客胜赔率差异＝预测−即时"),
    ("soccer.daily.col.desc.half_time_result", "半場賽果字串（與往績相同；作廢為「失效」）", "Half-time result string (same as history; void = Void)", "半场赛果字串（与往绩相同；作废为「失效」）"),
    ("soccer.daily.col.desc.final_result", "全場賽果字串（與往績相同；作廢為「失效」）", "Full-time result string (same as history; void = Void)", "全场赛果字串（与往绩相同；作废为「失效」）"),
    ("soccer.daily.col.desc.score_ht", "上半場主客入球（正式來源接入前為空）", "1st-half home/away goals (empty until official source connected)", "上半场主客入球（正式来源接入前为空）"),
    ("soccer.daily.col.desc.score_2h", "下半場單獨主客入球（正式來源接入前為空）", "2nd-half period home/away goals (empty until official source connected)", "下半场单独主客入球（正式来源接入前为空）"),
    ("soccer.daily.col.desc.score_ft", "正常時間全場主客入球（正式來源接入前為空）", "Full-time regulation home/away goals (empty until official source connected)", "正常时间全场主客入球（正式来源接入前为空）"),
    ("soccer.daily.col.desc.score_pen", "互射十二碼主客結果（正式來源接入前為空）", "Penalty shoot-out home/away (empty until official source connected)", "互射十二码主客结果（正式来源接入前为空）"),
    ("soccer.daily.col.desc.ui_et", "加時比分（版面保留欄；正式來源含義未核實前不入庫）", "Extra-time score (layout slot retained; not stored until source meaning verified)", "加时比分（版面保留栏；正式来源含义未核实前不入库）"),
    ("soccer.daily.col.desc.result_status", "賽果狀態（與 match_status／odds_status 分開；來源未核實前為空）", "Result status (separate from match_status/odds_status; empty until source verified)", "赛果状态（与 match_status／odds_status 分开；来源未核实前为空）"),
    ("soccer.daily.search_label", "搜尋", "Search", "搜索"),
    ("soccer.daily.search_placeholder", "搜尋目前顯示欄位…", "Search visible columns…", "搜索目前显示栏位…"),
    ("soccer.daily.search_no_match", "沒有符合搜尋條件的賽事", "No matches for this search", "没有符合搜索条件的赛事"),
    ("soccer.daily.pager.first", "第一頁", "First page", "第一页"),
    ("soccer.daily.pager.prev", "上一頁", "Previous page", "上一页"),
    ("soccer.daily.pager.next", "下一頁", "Next page", "下一页"),
    ("soccer.daily.pager.last", "最後一頁", "Last page", "最后一页"),
    ("soccer.daily.pager.nav", "賽事列表分頁", "Match list pagination", "赛事列表分页"),
    ("soccer.daily.pager.status", "目前頁 / 總頁 · 總場數", "Page / pages · matches", "当前页 / 总页 · 总场数"),
    ("soccer.daily.ingest_odds_section", "賠率更新結果", "Odds update result", "赔率更新结果"),
    ("soccer.daily.ingest_results_section", "正式賽果入庫結果", "Official results ingest result", "正式赛果入库结果"),
    ("soccer.daily.ingest_results_pending", "賽果尚未接入／未更新。", "Match results are not connected / not updated.", "赛果尚未接入／未更新。"),
    ("soccer.daily.ingest_skipped_missing", "找不到既有賽事（已跳過）", "Existing matches not found (skipped)", "找不到既有赛事（已跳过）"),
    (
        "soccer.daily.ingest_skipped_after_kickoff",
        "已開場（已下載、未更新賠率）",
        "After kickoff (downloaded, odds not updated)",
        "已开场（已下载、未更新赔率）",
    ),
    ("soccer.daily.ingest_skipped_status", "非本輪狀態（已跳過）", "Status out of scope this round (skipped)", "非本轮状态（已跳过）"),
    ("soccer.daily.ingest_skipped_unconfirmed", "未確認正式比分（已跳過）", "Official scores not confirmed (skipped)", "未确认正式比分（已跳过）"),
    ("soccer.daily.ingest_skipped_insufficient", "缺必要來源欄位未能建檔（已跳過）", "Missing required source fields; not created (skipped)", "缺必要来源栏位未能建档（已跳过）"),
    ("soccer.daily.ingest_history_inserted", "新建歷史賽事", "Historical matches created", "新建历史赛事"),
    ("soccer.daily.ingest_ht_applied", "已寫入上半場", "Half-time scores written", "已写入上半场"),
    ("soccer.daily.ingest_ft_applied", "已寫入正常時間全場", "Full-time scores written", "已写入正常时间全场"),
    ("soccer.daily.ingest_sh_applied", "已寫入下半場（FT−HT）", "Second-half scores written (FT−HT)", "已写入下半场（FT−HT）"),
    ("soccer.daily.ingest_match_num_total", "來源 matchNumByDate.total", "Source matchNumByDate.total", "来源 matchNumByDate.total"),
    ("soccer.daily.ingest_matches_returned", "回應 matches 數量", "Response matches count", "回应 matches 数量"),
    ("soccer.daily.ingest_no_existing", "回應沒有可更新的既有賽事，未更新資料", "No existing matches to update; no data changed", "回应没有可更新的既有赛事，未更新数据"),
    ("soccer.daily.sync_results_label", "上次正式賽果更新", "Last official results update", "上次正式赛果更新"),
    ("soccer.daily.layout.title", "UI 版面設定", "UI layout settings", "UI 版面设定"),
    (
        "soccer.daily.layout.mode_title",
        "每日賽事 — 版面設定",
        "Daily Matches — Layout",
        "每日赛事 — 版面设定",
    ),
    ("soccer.daily.layout.table_name_label", "表格名稱", "Table name", "表格名称"),
    ("soccer.daily.layout.table_name_value", "每日賽事", "Daily Matches", "每日赛事"),
    ("soccer.daily.layout.zebra_label", "列表間隔行底色", "Alternating row colour", "列表间隔行底色"),
    ("soccer.daily.layout.zebra_enable", "啟用", "Enable", "启用"),
    ("soccer.daily.layout.columns_title", "欄位顯示排序", "Column display order", "栏位显示排序"),
    ("soccer.daily.layout.save", "儲存版面設定", "Save layout", "保存版面设定"),
    ("soccer.daily.layout.cancel", "取消", "Cancel", "取消"),
    ("soccer.daily.layout.col_visible", "顯示", "Show", "显示"),
    ("soccer.daily.layout.col_name", "欄位名稱", "Column name", "栏位名称"),
    ("soccer.daily.layout.col_desc", "欄名說明", "Description", "栏名说明"),
    ("soccer.daily.layout.col_width", "欄寬", "Width", "栏宽"),
    ("soccer.daily.layout.col_sort", "排序方向", "Sort", "排序方向"),
    ("soccer.daily.layout.sort_empty", "空", "None", "空"),
    ("soccer.daily.layout.sort_asc", "升序", "Ascending", "升序"),
    ("soccer.daily.layout.sort_desc", "降序", "Descending", "降序"),
    ("soccer.daily.layout.move_up", "上移", "Move up", "上移"),
    ("soccer.daily.layout.move_down", "下移", "Move down", "下移"),
    ("soccer.daily.layout.drag", "拖曳", "Drag", "拖曳"),
    ("soccer.daily.layout.saved", "版面設定已儲存", "Layout saved", "版面设定已保存"),
    ("soccer.daily.layout.save_failed", "版面設定儲存失敗", "Failed to save layout", "版面设定保存失败"),
    ("soccer.daily.layout.width_invalid", "欄寬必須為 60 至 600 的整數", "Width must be an integer from 60 to 600", "栏宽必须为 60 至 600 的整数"),
    ("soccer.daily.layout.color.row_alt_gray", "淺灰", "Light grey", "浅灰"),
    ("soccer.daily.layout.color.row_alt_green", "淺綠", "Light green", "浅绿"),
    ("soccer.daily.layout.color.row_alt_blue", "淺藍", "Light blue", "浅蓝"),
    ("soccer.daily.layout.color.row_alt_sand", "淺沙", "Light sand", "浅沙"),
    ("soccer.daily.sync_odds_label", "賠率更新時間", "Odds updated at", "赔率更新时间"),
    ("soccer.daily.download_soccer", "下載足球賽事", "Download soccer matches", "下载足球赛事"),
    ("soccer.daily.submit_request", "送出請求", "Submit request", "送出请求"),
    ("soccer.daily.request_label", "Request", "Request", "Request"),
    ("soccer.daily.status_label", "Status", "Status", "Status"),
    ("soccer.daily.request_placeholder", "在此輸入或貼上 GraphQL 請求內容", "Enter or paste the GraphQL request here", "在此输入或粘贴 GraphQL 请求内容"),
    ("soccer.daily.request_not_connected", "下載請求尚未接通，請待確認 endpoint 及請求格式後再啟用。", "Download request is not connected yet. Enable after endpoint and request format are confirmed.", "下载请求尚未接通，请待确认 endpoint 及请求格式后再启用。"),
    ("soccer.daily.download_action_pending", "「下載足球賽事」操作行為尚未確認，暫不執行。", "The Download Soccer Matches action is not confirmed yet and will not run.", "「下载足球赛事」操作行为尚未确认，暂不执行。"),
    ("soccer.daily.load_preset_hint", "載入預設請求至 Request，不會立即下載。", "Loads the default request into Request; does not download immediately.", "加载默认请求至 Request，不会立即下载。"),
    ("soccer.daily.load_preset_loading", "正在載入預設請求…", "Loading default request…", "正在加载默认请求…"),
    ("soccer.daily.load_preset_success", "已載入預設請求，尚未送出", "Default request loaded; not submitted yet", "已加载默认请求，尚未送出"),
    ("soccer.daily.load_preset_empty_query", "尚未設定足球 GraphQL 請求", "Soccer GraphQL request is not configured yet", "尚未设定足球 GraphQL 请求"),
    ("soccer.daily.load_preset_file_missing", "預設請求檔案不存在", "Default request file does not exist", "默认请求文件不存在"),
    ("soccer.daily.load_preset_invalid_json", "預設請求 JSON 格式錯誤", "Default request JSON is invalid", "默认请求 JSON 格式错误"),
    ("soccer.daily.load_preset_invalid_fields", "預設請求內容格式不正確", "Default request content format is incorrect", "默认请求内容格式不正确"),
    ("soccer.daily.load_preset_unsupported", "不支援的請求類型", "Unsupported request type", "不支持的请求类型"),
    ("soccer.daily.load_preset_failed", "預設請求讀取失敗", "Failed to read the default request", "默认请求读取失败"),
    ("soccer.daily.load_preset_overwrite_confirm", "Request 內容已被修改，確定要以預設請求覆蓋嗎？", "Request content was modified. Overwrite it with the default request?", "Request 内容已被修改，确定要以默认请求覆盖吗？"),
    # Send / GraphQL status
    ("soccer.daily.send", "發送", "Send", "发送"),
    ("soccer.daily.sending", "正在發送請求…", "Sending request…", "正在发送请求…"),
    ("soccer.daily.send_complete", "請求完成", "Request completed", "请求完成"),
    ("soccer.daily.send_partial_errors", "請求完成（回應含 GraphQL 錯誤）", "Request completed (response contains GraphQL errors)", "请求完成（回应含 GraphQL 错误）"),
    ("soccer.daily.send_graphql_errors", "GraphQL 回應有錯誤", "GraphQL response has errors", "GraphQL 回应有错误"),
    ("soccer.daily.send_http_error", "上游 HTTP 錯誤", "Upstream HTTP error", "上游 HTTP 错误"),
    ("soccer.daily.send_non_json", "回應不是 JSON", "Response is not JSON", "回应不是 JSON"),
    ("soccer.daily.send_timeout", "請求逾時", "Request timed out", "请求逾时"),
    ("soccer.daily.send_connection_failed", "連線失敗", "Connection failed", "连接失败"),
    ("soccer.daily.send_rate_limited", "請求過於頻繁，請稍後再試", "Too many requests; please try again later", "请求过于频繁，请稍后再试"),
    ("soccer.daily.send_invalid_json", "JSON 格式錯誤", "Invalid JSON", "JSON 格式错误"),
    ("soccer.daily.send_invalid_payload", "請求內容不正確", "Request payload is invalid", "请求内容不正确"),
    ("soccer.daily.send_operation_not_allowed", "只允許 GraphQL query", "Only GraphQL query is allowed", "只允许 GraphQL query"),
    ("soccer.daily.send_payload_too_large", "請求內容過大", "Request payload is too large", "请求内容过大"),
    ("soccer.daily.status_result", "執行結果", "Result", "执行结果"),
    ("soccer.daily.status_http", "HTTP 狀態", "HTTP status", "HTTP 状态"),
    ("soccer.daily.status_elapsed", "耗時", "Elapsed", "耗时"),
    ("soccer.daily.status_body", "回應內容", "Response body", "回应内容"),
    ("soccer.daily.status_truncated", "（回應已截斷）", "(response truncated)", "（回应已截断）"),
    ("soccer.daily.send_no_matches", "請求完成（未見賽事資料）", "Request completed (no matches found)", "请求完成（未见赛事数据）"),
    # Ingest / sync time
    ("soccer.daily.updated_at_label", "更新資料時間", "Data updated at", "更新数据时间"),
    ("soccer.daily.updated_at_never", "尚未更新", "Not updated yet", "尚未更新"),
    ("soccer.daily.ingest_success", "入庫成功", "Ingest succeeded", "入库成功"),
    ("soccer.daily.ingest_failed", "入庫失敗，資料已回復至交易前狀態", "Ingest failed; database rolled back", "入库失败，数据已恢复至交易前状态"),
    ("soccer.daily.ingest_skipped", "未入庫", "Not ingested", "未入库"),
    ("soccer.daily.ingest_processed", "處理賽事", "Matches processed", "处理赛事"),
    ("soccer.daily.ingest_inserted", "新增", "Inserted", "新增"),
    ("soccer.daily.ingest_updated", "更新", "Updated", "更新"),
    ("soccer.daily.ingest_had_ok", "採用完整 HAD 賠率", "Complete HAD odds applied", "采用完整 HAD 赔率"),
    ("soccer.daily.ingest_had_missing", "未取得完整 HAD 賠率", "Complete HAD odds missing", "未取得完整 HAD 赔率"),
    ("soccer.daily.ingest_empty", "請求完成，回應沒有賽事，未執行入庫", "Request completed with no matches; ingest skipped", "请求完成，回应没有赛事，未执行入库"),
    ("soccer.daily.ingest_structure", "回應結構不符，未入庫", "Response structure mismatch; not ingested", "回应结构不符，未入库"),
    ("soccer.daily.ingest_truncated", "回應已截斷，未入庫", "Response truncated; not ingested", "回应已截断，未入库"),
    ("soccer.daily.ingest_graphql_errors", "GraphQL 有錯誤，未入庫", "GraphQL errors present; not ingested", "GraphQL 有错误，未入库"),
    ("soccer.daily.ingest_validation", "資料驗證失敗，未入庫", "Data validation failed; not ingested", "数据验证失败，未入库"),
    ("soccer.daily.ingest_init_required", "資料庫未初始化（缺少同步狀態表），請執行初始化", "Database not initialized (sync state table missing); please run init", "数据库未初始化（缺少同步状态表），请执行初始化"),
    ("soccer.daily.ingest_section", "入庫結果", "Ingest result", "入库结果"),
    ("soccer.daily.request_result", "請求結果", "Request result", "请求结果"),
)


def normalize_lang(lang: str | None) -> LangCode:
    if lang in LANG_COLUMN:
        return lang  # type: ignore[return-value]
    return DEFAULT_LANG


def _quote_ident(name: str) -> str:
    return '"' + name.replace('"', '""') + '"'


def report_translations_schema_diff(conn: sqlite3.Connection) -> str | None:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ? LIMIT 1;",
        (TRANSLATIONS_TABLE,),
    ).fetchone()
    if row is None:
        return None
    cols = {
        str(r["name"])
        for r in conn.execute(f"PRAGMA table_info({_quote_ident(TRANSLATIONS_TABLE)});")
    }
    expected = translations_expected_columns()
    missing = sorted(expected - cols)
    unexpected = sorted(cols - expected)
    if not missing and not unexpected:
        return None
    # Allow additive migration only for isDisable when that is the sole missing column.
    if missing == ["isDisable"] and not unexpected:
        return None
    parts = [f"表 `{TRANSLATIONS_TABLE}` 結構與預期不符。"]
    if missing:
        parts.append("缺少欄位: " + ", ".join(missing))
    if unexpected:
        parts.append("多餘欄位: " + ", ".join(unexpected))
    parts.append("不會刪表或重建；請手動處理後再初始化。")
    return "\n".join(parts)


def ensure_translations_schema(conn: sqlite3.Connection) -> None:
    """Create translations table / add isDisable if missing. Idempotent."""
    diff = report_translations_schema_diff(conn)
    if diff is not None:
        from hppv.soccer_db import SoccerSchemaMismatchError

        raise SoccerSchemaMismatchError(diff)

    conn.executescript(translations_schema_sql())
    cols = {
        str(r["name"])
        for r in conn.execute(f"PRAGMA table_info({_quote_ident(TRANSLATIONS_TABLE)});")
    }
    if "isDisable" not in cols:
        conn.execute(
            f'ALTER TABLE {_quote_ident(TRANSLATIONS_TABLE)} '
            f'ADD COLUMN {_quote_ident("isDisable")} INTEGER NOT NULL DEFAULT 0;'
        )


def seed_initial_translations(conn: sqlite3.Connection) -> int:
    """Insert missing seed keys only; never overwrite existing rows. Returns inserted count."""
    inserted = 0
    for text_key, zh_hant, en, zh_hans in INITIAL_TRANSLATIONS:
        exists = conn.execute(
            "SELECT 1 FROM translations WHERE text_key = ? LIMIT 1;",
            (text_key,),
        ).fetchone()
        if exists:
            continue
        conn.execute(
            """
            INSERT INTO translations (text_key, zh_hant, en, zh_hans, isDisable)
            VALUES (?, ?, ?, ?, 0);
            """,
            (text_key, zh_hant, en, zh_hans),
        )
        inserted += 1
    return inserted


# Product label renames: update only when all three langs still match the previous seed.
SEED_LABEL_RENAMES: tuple[
    tuple[str, tuple[str, str, str], tuple[str, str, str]],
    ...,
] = (
    (
        "nav.soccer_daily",
        ("足球每日賽事", "Daily Soccer Matches", "足球每日赛事"),
        ("足球資訊", "Soccer Info", "足球资讯"),
    ),
    (
        "soccer.daily.title",
        ("足球每日賽事", "Daily Soccer Matches", "足球每日赛事"),
        ("足球資訊", "Soccer Info", "足球资讯"),
    ),
    (
        "nav.soccer_daily",
        ("足球資料庫", "Soccer Database", "足球数据库"),
        ("足球資訊", "Soccer Info", "足球资讯"),
    ),
    (
        "soccer.daily.title",
        ("足球資料庫", "Soccer Database", "足球数据库"),
        ("足球資訊", "Soccer Info", "足球资讯"),
    ),
    (
        "soccer.daily.col.date",
        ("日期", "Date", "日期"),
        ("比賽日期", "Match Date", "比赛日期"),
    ),
    (
        "soccer.history.search_placeholder",
        ("搜尋主隊或客隊…", "Search home or away team…", "搜索主队或客队…"),
        (
            "搜尋賽事名稱、主隊或客隊…",
            "Search competition, home or away team…",
            "搜索赛事名称、主队或客队…",
        ),
    ),
    (
        "racing.daily.empty",
        ("沒有符合條件的排位資料", "No matching racecard rows", "没有符合条件的排位资料"),
        ("此場沒有排位資料", "No starters for this race", "此场没有排位资料"),
    ),
    (
        "racing.daily.col.weighted_win_rate",
        ("加權總勝出率", "Weighted win rate", "加权总胜出率"),
        ("加權總勝出率", "Weighted win rate", "加权总胜出率"),
    ),
    (
        "racing.daily.col.smoothed_weighted_rate",
        ("平滑加權率", "Smoothed weighted rate", "平滑加权率"),
        ("平滑加權率", "Smoothed weighted rate", "平滑加权率"),
    ),
    (
        "racing.daily.col.same_distance_win_rate",
        ("同程勝率 %", "Same-distance win %", "同程胜率 %"),
        ("同程勝率", "Same-distance win rate", "同程胜率"),
    ),
    (
        "racing.daily.col.same_distance_place_rate",
        ("同程位置率 %", "Same-distance place %", "同程位置率 %"),
        ("同程位置率", "Same-distance place rate", "同程位置率"),
    ),
    (
        "racing.daily.col.draw_win_rate",
        ("檔位勝出率 %", "Draw win %", "档位胜出率 %"),
        ("檔位勝出率", "Draw win rate", "档位胜出率"),
    ),
    (
        "racing.daily.col.draw_place_rate",
        ("檔位上名率 %", "Draw place %", "档位上名率 %"),
        ("檔位上名率", "Draw place rate", "档位上名率"),
    ),
    (
        "racing.daily.col.attainment_rate",
        ("達標率 %", "Attainment %", "达标率 %"),
        ("達標率", "Attainment rate", "达标率"),
    ),
    (
        "racing.draw_statistics.col.win_pct",
        ("勝出率", "W%", "胜出率"),
        ("勝出率", "W", "胜出率"),
    ),
    (
        "racing.draw_statistics.col.quinella_pct",
        ("入Q率", "Q%", "入Q率"),
        ("入Q率", "Q", "入Q率"),
    ),
    (
        "racing.draw_statistics.col.place_pct",
        ("上名率", "P%", "上名率"),
        ("上名率", "P", "上名率"),
    ),
    (
        "racing.draw_statistics.col.top4_pct",
        ("前4名率", "F%", "前4名率"),
        ("前4名率", "F", "前4名率"),
    ),
    (
        "racing.horse_form.same_distance",
        ("同程往績", "Same distance", "同程往绩"),
        ("同場同程往績", "Same venue + distance", "同场同程往绩"),
    ),
    (
        "racing.horse_form.summary",
        ("近場成績統計", "Place summary", "近场成绩统计"),
        ("其他統計資料", "Other statistics", "其他统计资料"),
    ),
    (
        "racing.horse_form.summary_st",
        ("近場成績統計（ST）", "Place summary (ST)", "近场成绩统计（ST）"),
        ("其他統計資料", "Other statistics", "其他统计资料"),
    ),
    # Racing search_op → shared/soccer canonical wording (do not leave 「大約」 etc.).
    (
        "racing.history.search_op.label",
        ("搜尋方式", "Search mode", "搜索方式"),
        ("條件", "Condition", "条件"),
    ),
    (
        "racing.history.search_op.approx",
        ("大約", "Approx", "大约"),
        ("近似", "Approximate", "近似"),
    ),
    (
        "racing.history.search_op.not_contains",
        ("不包含", "Not contains", "不包含"),
        ("不包含", "Does not contain", "不包含"),
    ),
    (
        "racing.history.search_op.starts",
        ("開頭", "Starts with", "开头"),
        ("開頭是", "Starts with", "开头是"),
    ),
    (
        "racing.history.search_op.ends",
        ("結尾", "Ends with", "结尾"),
        ("結尾是", "Ends with", "结尾是"),
    ),
    (
        "racing.history.layout.save",
        ("儲存", "Save", "保存"),
        ("儲存版面設定", "Save layout", "保存版面设定"),
    ),
    (
        "racing.history.layout.saved",
        ("版面已儲存", "Layout saved", "版面已保存"),
        ("版面設定已儲存", "Layout saved", "版面设定已保存"),
    ),
    (
        "racing.history.layout.save_failed",
        ("版面儲存失敗", "Failed to save layout", "版面保存失败"),
        ("版面設定儲存失敗", "Failed to save layout", "版面设定保存失败"),
    ),
    (
        "racing.history.layout.column",
        ("欄位", "Column", "栏位"),
        ("欄位名稱", "Column name", "栏位名称"),
    ),
    (
        "racing.history.layout.width",
        ("寬度", "Width", "宽度"),
        ("欄寬", "Width", "栏宽"),
    ),
    (
        "racing.history.layout.sort",
        ("排序", "Sort", "排序"),
        ("排序方向", "Sort", "排序方向"),
    ),
    (
        "racing.history.layout.visible",
        ("顯示", "Visible", "显示"),
        ("顯示", "Show", "显示"),
    ),
    # Soccer daily ‹› jump by cursorStep pages; tips stay「頁」.
    (
        "soccer.daily.pager.first",
        ("第一場", "First match", "第一场"),
        ("第一頁", "First page", "第一页"),
    ),
    (
        "soccer.daily.pager.prev",
        ("上一場", "Previous match", "上一场"),
        ("上一頁", "Previous page", "上一页"),
    ),
    (
        "soccer.daily.pager.next",
        ("下一場", "Next match", "下一场"),
        ("下一頁", "Next page", "下一页"),
    ),
    (
        "soccer.daily.pager.last",
        ("最後一場", "Last match", "最后一场"),
        ("最後一頁", "Last page", "最后一页"),
    ),
    (
        "soccer.daily.pager.nav",
        ("賽事列表導覽", "Match list navigation", "赛事列表导览"),
        ("賽事列表分頁", "Match list pagination", "赛事列表分页"),
    ),
    (
        "soccer.daily.pager.first",
        ("首頁", "First page", "首页"),
        ("第一頁", "First page", "第一页"),
    ),
    (
        "soccer.daily.pager.status",
        ("目前場次 / 總場數", "Current match / total matches", "当前场次 / 总场数"),
        ("目前頁 / 總頁 · 總場數", "Page / pages · matches", "当前页 / 总页 · 总场数"),
    ),
    (
        "soccer.daily.pager.status",
        ("目前頁 / 總頁數", "Current page / total pages", "当前页 / 总页数"),
        ("目前頁 / 總頁 · 總場數", "Page / pages · matches", "当前页 / 总页 · 总场数"),
    ),
)


def apply_seed_label_renames(conn: sqlite3.Connection) -> int:
    """Apply known product renames without clobbering user-customized labels."""
    updated = 0
    for text_key, old, new in SEED_LABEL_RENAMES:
        cur = conn.execute(
            """
            UPDATE translations
            SET zh_hant = ?, en = ?, zh_hans = ?
            WHERE text_key = ?
              AND zh_hant = ? AND en = ? AND zh_hans = ?;
            """,
            (new[0], new[1], new[2], text_key, old[0], old[1], old[2]),
        )
        updated += int(cur.rowcount or 0)
    return updated


def row_to_dict(row: sqlite3.Row) -> dict[str, Any]:
    return {
        "TxId": int(row["TxId"]),
        "text_key": str(row["text_key"]),
        "zh_hant": str(row["zh_hant"]),
        "en": str(row["en"]),
        "zh_hans": str(row["zh_hans"]),
        "isDisable": bool(int(row["isDisable"])),
    }


def list_translations(
    db_path: Path,
    *,
    q: str = "",
    status: StatusFilter = "all",
) -> list[dict[str, Any]]:
    """List translations for maintenance UI (includes disabled)."""
    clauses: list[str] = []
    params: list[Any] = []
    if status == "active":
        clauses.append("isDisable = 0")
    elif status == "disabled":
        clauses.append("isDisable = 1")

    q = (q or "").strip()
    if q:
        like = f"%{q}%"
        clauses.append(
            "(text_key LIKE ? OR zh_hant LIKE ? OR en LIKE ? OR zh_hans LIKE ?)"
        )
        params.extend([like, like, like, like])

    where = (" WHERE " + " AND ".join(clauses)) if clauses else ""
    sql = (
        "SELECT TxId, text_key, zh_hant, en, zh_hans, isDisable "
        f"FROM translations{where} ORDER BY text_key COLLATE NOCASE;"
    )
    with get_connection(db_path) as conn:
        rows = conn.execute(sql, params).fetchall()
    return [row_to_dict(r) for r in rows]


def get_translation_by_id(db_path: Path, tx_id: int) -> dict[str, Any] | None:
    with get_connection(db_path) as conn:
        row = conn.execute(
            "SELECT TxId, text_key, zh_hant, en, zh_hans, isDisable "
            "FROM translations WHERE TxId = ?;",
            (tx_id,),
        ).fetchone()
    return row_to_dict(row) if row else None


def _require_nonempty(label: str, value: str) -> str:
    text = (value or "").strip()
    if not text:
        raise TranslationError(label)
    return text


def create_translation(
    db_path: Path,
    *,
    text_key: str,
    zh_hant: str,
    en: str,
    zh_hans: str,
) -> dict[str, Any]:
    key = _require_nonempty("key_required", text_key)
    zh_hant_v = _require_nonempty("content_required", zh_hant)
    en_v = _require_nonempty("content_required", en)
    zh_hans_v = _require_nonempty("content_required", zh_hans)
    try:
        with get_connection(db_path) as conn:
            cur = conn.execute(
                """
                INSERT INTO translations (text_key, zh_hant, en, zh_hans, isDisable)
                VALUES (?, ?, ?, ?, 0);
                """,
                (key, zh_hant_v, en_v, zh_hans_v),
            )
            tx_id = int(cur.lastrowid)
            row = conn.execute(
                "SELECT TxId, text_key, zh_hant, en, zh_hans, isDisable "
                "FROM translations WHERE TxId = ?;",
                (tx_id,),
            ).fetchone()
    except sqlite3.IntegrityError as e:
        raise TranslationError("key_duplicate") from e
    assert row is not None
    return row_to_dict(row)


def update_translation(
    db_path: Path,
    tx_id: int,
    *,
    zh_hant: str,
    en: str,
    zh_hans: str,
) -> dict[str, Any]:
    zh_hant_v = _require_nonempty("content_required", zh_hant)
    en_v = _require_nonempty("content_required", en)
    zh_hans_v = _require_nonempty("content_required", zh_hans)
    with get_connection(db_path) as conn:
        cur = conn.execute(
            """
            UPDATE translations
            SET zh_hant = ?, en = ?, zh_hans = ?
            WHERE TxId = ?;
            """,
            (zh_hant_v, en_v, zh_hans_v, tx_id),
        )
        if cur.rowcount == 0:
            raise TranslationError("not_found")
        row = conn.execute(
            "SELECT TxId, text_key, zh_hant, en, zh_hans, isDisable "
            "FROM translations WHERE TxId = ?;",
            (tx_id,),
        ).fetchone()
    assert row is not None
    return row_to_dict(row)


def set_translation_disabled(db_path: Path, tx_id: int, disabled: bool) -> dict[str, Any]:
    flag = 1 if disabled else 0
    with get_connection(db_path) as conn:
        cur = conn.execute(
            "UPDATE translations SET isDisable = ? WHERE TxId = ?;",
            (flag, tx_id),
        )
        if cur.rowcount == 0:
            raise TranslationError("not_found")
        row = conn.execute(
            "SELECT TxId, text_key, zh_hant, en, zh_hans, isDisable "
            "FROM translations WHERE TxId = ?;",
            (tx_id,),
        ).fetchone()
    assert row is not None
    return row_to_dict(row)


def load_active_text_map(db_path: Path, lang: str) -> dict[str, str]:
    """Load active translations for one language (request-scoped use)."""
    lang_n = normalize_lang(lang)
    col = LANG_COLUMN[lang_n]
    with get_connection(db_path) as conn:
        rows = conn.execute(
            f"SELECT text_key, {_quote_ident(col)} AS txt "
            "FROM translations WHERE isDisable = 0;"
        ).fetchall()
    return {str(r["text_key"]): str(r["txt"]) for r in rows}


def translate(text_map: dict[str, str], key: str) -> str:
    """Resolve one key; missing/disabled -> [key] + warning. No cross-lang fallback."""
    value = text_map.get(key)
    if value is None or value == "":
        logger.warning("Missing or disabled translation key: %s", key)
        return f"[{key}]"
    return value


def history_column_i18n_maps(
    text_map: dict[str, str],
    catalog_keys: list[str] | tuple[str, ...],
) -> tuple[dict[str, str], dict[str, str]]:
    """
    Labels/descriptions for history layout UI and table headers.

    Catalog remains the source of which columns exist. Missing translations
    fall back to the field key (label) or empty string (description).
    """
    labels: dict[str, str] = {}
    descs: dict[str, str] = {}
    for key in catalog_keys:
        raw_label = (text_map.get(f"soccer.history.col.{key}") or "").strip()
        labels[key] = raw_label if raw_label else key
        raw_desc = (text_map.get(f"soccer.history.col.desc.{key}") or "").strip()
        descs[key] = raw_desc
    return labels, descs


# Daily Matches catalog key → translation key (matches soccer_daily.html COL_LABEL).
_DAILY_COLUMN_LABEL_TEXT_KEYS: dict[str, str] = {
    "match_date": "soccer.daily.col.date",
    "kickoff_hhmm": "soccer.daily.col.time",
    "match_code": "soccer.daily.col.match_code",
    "icon": "soccer.daily.col.icon",
    "competition_code": "soccer.daily.col.competition_code",
    "competition_name_zh": "soccer.daily.col.competition_name",
    "home_team": "soccer.daily.col.home",
    "away_team": "soccer.daily.col.away",
    "home_odds": "soccer.daily.odds.home",
    "draw_odds": "soccer.daily.odds.draw",
    "away_odds": "soccer.daily.odds.away",
    "pred_home_odds": "soccer.daily.col.pred_home_odds",
    "pred_draw_odds": "soccer.daily.col.pred_draw_odds",
    "pred_away_odds": "soccer.daily.col.pred_away_odds",
    "home_odds_diff": "soccer.daily.col.home_odds_diff",
    "draw_odds_diff": "soccer.daily.col.draw_odds_diff",
    "away_odds_diff": "soccer.daily.col.away_odds_diff",
    "score_ht": "soccer.daily.col.ht",
    "score_2h": "soccer.daily.col.2h",
    "score_ft": "soccer.daily.col.ft",
    "half_time_result": "soccer.daily.col.half_time_result",
    "final_result": "soccer.daily.col.final_result",
    "ui_et": "soccer.daily.col.et",
    "score_pen": "soccer.daily.col.pen",
    "result_status": "soccer.daily.col.result_status",
}


def daily_column_i18n_maps(
    text_map: dict[str, str],
    catalog_keys: list[str] | tuple[str, ...],
) -> tuple[dict[str, str], dict[str, str]]:
    """
    Labels/descriptions for daily-matches layout UI and export headers.

    Uses the same text-key aliases as the daily Matches table (not history keys).
    """
    labels: dict[str, str] = {}
    descs: dict[str, str] = {}
    for key in catalog_keys:
        label_text_key = _DAILY_COLUMN_LABEL_TEXT_KEYS.get(key) or f"soccer.daily.col.{key}"
        raw_label = (text_map.get(label_text_key) or "").strip()
        labels[key] = raw_label if raw_label else key
        raw_desc = (text_map.get(f"soccer.daily.col.desc.{key}") or "").strip()
        descs[key] = raw_desc
    return labels, descs

