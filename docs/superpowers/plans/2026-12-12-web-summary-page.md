# Web Summary Page Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Add a `/summary` page to `cdl web` showing daily and monthly cost/token totals, with per-project drill-down for a day or month.

**Architecture:** Server-rendered HTML, no JS. Aggregation lives in `cdl/insights/extractor.py` (one shared scan of `~/.claude/projects/*/*.jsonl`), HTML in `cdl/insights/_templates.py`, routing in `cdl/insights/server.py`. Sessions are bucketed by local start date, same as `activity_heatmap`.

**Tech Stack:** Python stdlib only (`http.server`, `html`, `urllib.parse`); pytest via `uv run pytest`.

**Spec:** `docs/superpowers/specs/2026-12-12-web-summary-page-design.md`

## Global Constraints

- No external dependencies, no JS chart libraries (project is stdlib-only).
- Summary numbers must not disagree with the heatmap / project list: same data source (`CLAUDE_PROJECTS_DIR`), same `_build_session_meta`, same local-start-date rule.
- Cost calculation is NOT changed (flat input/output rate stays).
- Daily view: last 90 days with activity. Monthly view: all months. Newest first.
- Code comments in English. Line length ≤ 100 (ruff).

## Review Focus

1. Malformed period in URL (`/summary/2026-13`, `/summary/abc`, `/summary/2026-12-32`) → 404 page, never a 500/traceback. Test in Task 2 and Task 4.
2. No sessions at all (missing or empty `claude_dir`) → empty-state text, and the cost-bar width calc must not divide by zero. Test in Task 3.
3. Project names containing `<`, `&`, spaces → HTML-escaped text and `quote()`d hrefs. Test in Task 3.
4. Session whose UTC timestamp falls on a different local date → bucketed by local date (via `_to_local`). Test in Task 2.
5. Unknown `?view=` value → falls back to daily view. Test in Task 4.

---

### Task 1: Split input/output tokens on SessionMeta

**Files:**
- Modify: `cdl/models.py` (`SessionMeta`)
- Modify: `cdl/session_reader.py:169-179` (`_build_session_meta` return)
- Test: `tests/test_session_reader.py`

**Interfaces:**
- Produces: `SessionMeta.input_tokens: int = 0`, `SessionMeta.output_tokens: int = 0` (declared after `start_time`, before `messages`, with defaults so existing constructors keep working).

- [ ] **Step 1: Write the failing test** in `tests/test_session_reader.py`

```python
def test_load_session_meta_splits_input_output_tokens(tmp_path):
    p = tmp_path / "abc.jsonl"
    lines = [
        {"type": "user", "timestamp": "2026-12-01T10:00:00Z",
         "message": {"content": "hi"}},
        {"type": "assistant", "timestamp": "2026-12-01T10:00:05Z",
         "message": {"usage": {"input_tokens": 100, "output_tokens": 40}}},
        {"type": "assistant", "timestamp": "2026-12-01T10:00:09Z",
         "message": {"usage": {"input_tokens": 10, "output_tokens": 5}}},
    ]
    p.write_text("\n".join(json.dumps(x) for x in lines))
    meta = load_session_meta(p)
    assert meta.input_tokens == 110
    assert meta.output_tokens == 45
    assert meta.total_tokens == 155
```

- [ ] **Step 2: Run** `uv run pytest tests/test_session_reader.py -k splits_input_output -v` → FAIL (`AttributeError` / unexpected kwarg).
- [ ] **Step 3: Implement** — add the two fields to `SessionMeta`; pass `input_tokens=total_input, output_tokens=total_output` in `_build_session_meta`.
- [ ] **Step 4: Run** `uv run pytest -q` → all PASS.
- [ ] **Step 5: Commit**

```bash
git add cdl/models.py cdl/session_reader.py tests/test_session_reader.py
git commit -m "feat: track input/output tokens separately on SessionMeta"
```

---

### Task 2: Summary aggregation functions

**Files:**
- Modify: `cdl/insights/extractor.py`
- Create: `tests/test_insights_summary.py`

**Interfaces:**
- Consumes: `SessionMeta.input_tokens`, `.output_tokens` (Task 1); existing `_build_session_meta`, `load_jsonl`, `decode_project_name`, `_to_local`.
- Produces:
  - `_iter_sessions(claude_dir: Path) -> Iterator[tuple[date, str, SessionMeta]]` — (local start date, project name, meta); skips `meta is None` or `start_time is None`; yields nothing if dir missing.
  - `daily_summary(days: int = 90, claude_dir: Path = CLAUDE_PROJECTS_DIR) -> list[dict[str, Any]]`
  - `monthly_summary(claude_dir: Path = CLAUDE_PROJECTS_DIR) -> list[dict[str, Any]]`
  - Row shape (both): `{"key": "YYYY-MM-DD" | "YYYY-MM", "sessions": int, "input_tokens": int, "output_tokens": int, "total_tokens": int, "cost_usd": float}`, sorted by `key` desc, only keys with ≥1 session. `daily_summary` keeps dates in `[today - days + 1, today]`.
  - `period_breakdown(period: str, claude_dir: Path = CLAUDE_PROJECTS_DIR) -> dict[str, Any] | None` → `{"period": str, "kind": "day" | "month", "totals": <row without "key">, "projects": [<row with "name" instead of "key">, ...]}`, projects sorted by `cost_usd` desc. Returns `None` if `period` is not a valid date (`YYYY-MM-DD`, parsed with `date.fromisoformat`) or month (`YYYY-MM`, regex `\d{4}-\d{2}` + month 1–12), or if no sessions match.

- [ ] **Step 1: Write failing tests** in `tests/test_insights_summary.py`. Add a helper `_write_session(claude_dir, project_dir, sid, ts, inp, out)` that writes one user + one assistant record with `usage` into `claude_dir/project_dir/sid.jsonl`. Use timestamps relative to `date.today()` for daily tests; build them as local-naive ISO strings (`datetime.combine(d, time(12)).isoformat()`) so local date is unambiguous. Tests:
  - `test_daily_summary_groups_by_day` — 2 sessions today (proj A, B), 1 yesterday → 2 rows, `rows[0]["key"] == today.isoformat()`, `rows[0]["sessions"] == 2`, token sums correct.
  - `test_daily_summary_excludes_older_than_window` — session at `today - 100 days`, `daily_summary(days=90)` → `[]`.
  - `test_monthly_summary_groups_by_month` — sessions on `2026-11-03`, `2026-11-20`, `2026-12-01` (noon local) → keys `["2026-12", "2026-11"]`, Nov sessions == 2.
  - `test_period_breakdown_day_per_project` — 2 sessions proj A, 1 proj B same day → `projects` names ordered by cost desc, `totals["sessions"] == 3`, `kind == "day"`.
  - `test_period_breakdown_month` — `kind == "month"`, includes all sessions in month.
  - `test_period_breakdown_invalid` — parametrize `["abc", "2026-13", "2026-12-32", "2026-1", ""]` → `None`.
  - `test_period_breakdown_no_sessions` → `None`.
  - `test_buckets_by_local_date` — session with UTC-aware timestamp; expected key is `datetime.fromisoformat(ts).astimezone().date().isoformat()` (keeps test TZ-independent).
  - `test_missing_dir_returns_empty` — nonexistent dir → `daily_summary == []`, `monthly_summary == []`.
- [ ] **Step 2: Run** `uv run pytest tests/test_insights_summary.py -v` → FAIL (ImportError).
- [ ] **Step 3: Implement** the four functions. Refactor `activity_heatmap` to use `_iter_sessions` too (keeps one bucketing rule).
- [ ] **Step 4: Run** `uv run pytest -q` → all PASS.
- [ ] **Step 5: Commit**

```bash
git add cdl/insights/extractor.py tests/test_insights_summary.py
git commit -m "feat: add daily/monthly summary aggregation for web UI"
```

---

### Task 3: Summary page templates + site nav

**Files:**
- Modify: `cdl/insights/_templates.py`
- Test: `tests/test_insights_summary.py`

**Interfaces:**
- Consumes: row/breakdown dict shapes from Task 2.
- Produces:
  - `summary_html(rows: list[dict[str, Any]], view: str) -> str` — `view` is `"daily"` or `"monthly"`.
  - `breakdown_html(breakdown: dict[str, Any]) -> str`
  - `_nav(active: str) -> str` — `Overview` (`/`) and `Summary` (`/summary`) links; inserted into every existing `site-header` (index, project, session, not-found).

- [ ] **Step 1: Write failing tests:**
  - `test_summary_html_daily_rows_link_to_breakdown` — row key `2026-12-12` → output contains `href="/summary/2026-12-12"`, `$0.8400`-style cost via `_fmt_cost`, and the Daily tab marked active.
  - `test_summary_html_monthly_tab` — `view="monthly"` → contains `href="/summary/2026-12"` and a link back to `/summary` (daily tab).
  - `test_summary_html_empty` — `rows=[]` → contains `No sessions` and does not raise.
  - `test_summary_html_bar_widths` — two rows cost 1.0 and 0.5 → contains `width:100%` and `width:50%`.
  - `test_summary_html_zero_cost_no_crash` — rows with `cost_usd == 0` → no `ZeroDivisionError`, widths `0%`.
  - `test_breakdown_html_escapes_project_name` — project `a<b & c` → `a&lt;b &amp; c` in text and `/project/a%3Cb%20%26%20c` in href.
  - `test_index_html_has_nav` — `index_html({}, [])` contains `href="/summary"`.
- [ ] **Step 2: Run** `uv run pytest tests/test_insights_summary.py -v` → new tests FAIL.
- [ ] **Step 3: Implement.** Page layout per spec: header with nav; tab links (`/summary`, `/summary?view=monthly`); totals line (sum of shown rows: cost, tokens, sessions) as `stat-cards`; `data-table` with columns `Date|Month, Sessions, Input, Output, Total, Cost, <bar>`. Bar: `<div class="cost-bar" style="width:{pct:.0f}%">` where `pct = cost / max_cost * 100` (0 when `max_cost == 0`). Breakdown page: back link to `/summary` (or `/summary?view=monthly` for months), totals `stat-cards`, per-project table linking to `/project/{quote(name)}`. Add CSS for `.nav`, `.tabs`, `.cost-bar` to `_CSS` using existing variables. Also wrap heatmap cells with activity in `<a href="/summary/{ds}">` in `_build_calendar`.
- [ ] **Step 4: Run** `uv run pytest -q` → all PASS.
- [ ] **Step 5: Commit**

```bash
git add cdl/insights/_templates.py tests/test_insights_summary.py
git commit -m "feat: add summary and breakdown page templates with site nav"
```

---

### Task 4: Routes + docs

**Files:**
- Modify: `cdl/insights/server.py`
- Modify: `README.md` (Commands/Web UI mention), `CHANGELOG.md` (Unreleased entry)
- Test: `tests/test_insights_summary.py`

**Interfaces:**
- Consumes: `daily_summary`, `monthly_summary`, `period_breakdown` (Task 2); `summary_html`, `breakdown_html` (Task 3).

- [ ] **Step 1: Write failing tests** that start `HTTPServer(("127.0.0.1", 0), _Handler)` in a thread and fetch with `urllib.request`; monkeypatch `cdl.insights.server.daily_summary` / `monthly_summary` / `period_breakdown` to return fixed data:
  - `test_route_summary_default_daily` — `/summary` → 200, daily stub called.
  - `test_route_summary_monthly` — `/summary?view=monthly` → 200, monthly stub called.
  - `test_route_summary_unknown_view_falls_back` — `/summary?view=foo` → 200, daily stub called.
  - `test_route_breakdown_ok` — `/summary/2026-12-12` → 200.
  - `test_route_breakdown_invalid_404` — stub returns `None`; `/summary/abc` → 404.
- [ ] **Step 2: Run** `uv run pytest tests/test_insights_summary.py -k route -v` → FAIL.
- [ ] **Step 3: Implement** in `do_GET`: parse `parse_qs(urlparse(self.path).query)` for `view`; `/summary` → `summary_html(...)`; `/summary/{period}` → `breakdown_html` or `not_found_html` with 404. Update module docstring route list. Add README line under Web UI and CHANGELOG entry.
- [ ] **Step 4: Run** `uv run pytest -q` → all PASS. Then manual check: `uv run python -m cdl web --port 8799`, open `/summary`, `/summary?view=monthly`, click a row and a heatmap cell.
- [ ] **Step 5: Commit**

```bash
git add cdl/insights/server.py tests/test_insights_summary.py README.md CHANGELOG.md
git commit -m "feat: serve /summary daily/monthly pages in web UI"
```
