"""
tests/test_insights_summary.py
Tests for the web UI daily/monthly summary (aggregation, templates, routes).
"""

from __future__ import annotations

import json
from datetime import date, datetime, time, timedelta
from pathlib import Path

import pytest

from cdl.insights._templates import breakdown_html, index_html, summary_html
from cdl.insights.extractor import daily_summary, monthly_summary, period_breakdown


def _write_session(
    claude_dir: Path, project_dir: str, sid: str, ts: str, inp: int, out: int
) -> None:
    d = claude_dir / project_dir
    d.mkdir(parents=True, exist_ok=True)
    lines = [
        {"type": "user", "timestamp": ts, "message": {"content": "hello"}},
        {
            "type": "assistant",
            "timestamp": ts,
            "message": {"usage": {"input_tokens": inp, "output_tokens": out}},
        },
    ]
    (d / f"{sid}.jsonl").write_text("\n".join(json.dumps(x) for x in lines))


def _noon(d: date) -> str:
    # Local-naive timestamp so the local date is unambiguous
    return datetime.combine(d, time(12)).isoformat()


PROJ_A = "-Users-foo-Desktop-alpha"
PROJ_B = "-Users-foo-Desktop-beta"


# ---------------------------------------------------------------------------
# Aggregation
# ---------------------------------------------------------------------------


def test_daily_summary_groups_by_day(tmp_path):
    today = date.today()
    yesterday = today - timedelta(days=1)
    _write_session(tmp_path, PROJ_A, "s1", _noon(today), 100, 10)
    _write_session(tmp_path, PROJ_B, "s2", _noon(today), 200, 20)
    _write_session(tmp_path, PROJ_A, "s3", _noon(yesterday), 50, 5)

    rows = daily_summary(claude_dir=tmp_path)

    assert [r["key"] for r in rows] == [today.isoformat(), yesterday.isoformat()]
    assert rows[0]["sessions"] == 2
    assert rows[0]["input_tokens"] == 300
    assert rows[0]["output_tokens"] == 30
    assert rows[0]["total_tokens"] == 330
    assert rows[0]["cost_usd"] > rows[1]["cost_usd"] > 0


def test_daily_summary_excludes_older_than_window(tmp_path):
    _write_session(tmp_path, PROJ_A, "s1", _noon(date.today() - timedelta(days=100)), 1, 1)
    assert daily_summary(days=90, claude_dir=tmp_path) == []


def test_monthly_summary_groups_by_month(tmp_path):
    _write_session(tmp_path, PROJ_A, "s1", _noon(date(2026, 11, 3)), 10, 1)
    _write_session(tmp_path, PROJ_B, "s2", _noon(date(2026, 11, 20)), 10, 1)
    _write_session(tmp_path, PROJ_A, "s3", _noon(date(2026, 12, 1)), 10, 1)

    rows = monthly_summary(claude_dir=tmp_path)

    assert [r["key"] for r in rows] == ["2026-12", "2026-11"]
    assert rows[1]["sessions"] == 2
    assert rows[1]["total_tokens"] == 22


def test_period_breakdown_day_per_project(tmp_path):
    d = date(2026, 12, 5)
    _write_session(tmp_path, PROJ_A, "s1", _noon(d), 10, 1)
    _write_session(tmp_path, PROJ_A, "s2", _noon(d), 10, 1)
    _write_session(tmp_path, PROJ_B, "s3", _noon(d), 1000, 100)
    _write_session(tmp_path, PROJ_B, "s4", _noon(d + timedelta(days=1)), 5, 5)

    result = period_breakdown("2026-12-05", claude_dir=tmp_path)

    assert result is not None
    assert result["kind"] == "day"
    assert result["period"] == "2026-12-05"
    assert [p["name"] for p in result["projects"]] == ["beta", "alpha"]
    assert result["projects"][1]["sessions"] == 2
    assert result["totals"]["sessions"] == 3
    assert result["totals"]["total_tokens"] == 1122


def test_period_breakdown_month(tmp_path):
    _write_session(tmp_path, PROJ_A, "s1", _noon(date(2026, 12, 1)), 10, 1)
    _write_session(tmp_path, PROJ_B, "s2", _noon(date(2026, 12, 31)), 10, 1)
    _write_session(tmp_path, PROJ_B, "s3", _noon(date(2026, 11, 30)), 10, 1)

    result = period_breakdown("2026-12", claude_dir=tmp_path)

    assert result is not None
    assert result["kind"] == "month"
    assert result["totals"]["sessions"] == 2


@pytest.mark.parametrize("period", ["abc", "2026-13", "2026-12-32", "2026-1", "", "2026-00"])
def test_period_breakdown_invalid(tmp_path, period):
    _write_session(tmp_path, PROJ_A, "s1", _noon(date(2026, 12, 1)), 10, 1)
    assert period_breakdown(period, claude_dir=tmp_path) is None


def test_period_breakdown_no_sessions(tmp_path):
    _write_session(tmp_path, PROJ_A, "s1", _noon(date(2026, 12, 1)), 10, 1)
    assert period_breakdown("2026-10-01", claude_dir=tmp_path) is None


def test_buckets_by_local_date(tmp_path):
    ts = "2026-12-01T23:30:00+00:00"
    _write_session(tmp_path, PROJ_A, "s1", ts, 10, 1)
    expected = datetime.fromisoformat(ts).astimezone().date().isoformat()

    result = period_breakdown(expected, claude_dir=tmp_path)

    assert result is not None
    assert result["totals"]["sessions"] == 1


def test_missing_dir_returns_empty(tmp_path):
    missing = tmp_path / "nope"
    assert daily_summary(claude_dir=missing) == []
    assert monthly_summary(claude_dir=missing) == []


# ---------------------------------------------------------------------------
# Templates
# ---------------------------------------------------------------------------


def _row(key: str, cost: float) -> dict:
    return {
        "key": key,
        "sessions": 1,
        "input_tokens": 100,
        "output_tokens": 20,
        "total_tokens": 120,
        "cost_usd": cost,
    }


def test_summary_html_daily_rows_link_to_breakdown():
    html = summary_html([_row("2026-12-12", 0.84)], "daily")
    assert 'href="/summary/2026-12-12"' in html
    assert "$0.8400" in html
    assert 'class="tab active" href="/summary"' in html


def test_summary_html_monthly_tab():
    html = summary_html([_row("2026-12", 1.0)], "monthly")
    assert 'href="/summary/2026-12"' in html
    assert 'class="tab active" href="/summary?view=monthly"' in html
    assert 'class="tab" href="/summary"' in html


def test_summary_html_empty():
    html = summary_html([], "daily")
    assert "No sessions" in html


def test_summary_html_bar_widths():
    html = summary_html([_row("2026-12-12", 1.0), _row("2026-12-11", 0.5)], "daily")
    assert "width:100%" in html
    assert "width:50%" in html


def test_summary_html_zero_cost_no_crash():
    html = summary_html([_row("2026-12-12", 0.0)], "daily")
    assert "width:0%" in html


def test_breakdown_html_escapes_project_name():
    totals = {k: v for k, v in _row("x", 1.0).items() if k != "key"}
    breakdown = {
        "period": "2026-12-12",
        "kind": "day",
        "totals": totals,
        "projects": [{"name": "a<b & c", **totals}],
    }
    html = breakdown_html(breakdown)
    assert "a&lt;b &amp; c" in html
    assert 'href="/project/a%3Cb%20%26%20c"' in html
    assert "a<b & c" not in html


def test_breakdown_html_month_back_link():
    totals = {k: v for k, v in _row("x", 1.0).items() if k != "key"}
    breakdown = {"period": "2026-12", "kind": "month", "totals": totals, "projects": []}
    assert 'href="/summary?view=monthly"' in breakdown_html(breakdown)


def test_index_html_has_nav():
    assert 'href="/summary"' in index_html({}, [])


def test_index_heatmap_active_day_links_to_breakdown():
    today = date.today().isoformat()
    assert f'href="/summary/{today}"' in index_html({today: 0.5}, [])
