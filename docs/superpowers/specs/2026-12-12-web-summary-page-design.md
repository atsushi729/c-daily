# Web UI: Daily / Monthly Summary Page — Design

## Intent

Let the user see how much cost and how many tokens Claude Code consumed, per day
and per month, in the `cdl web` UI. Today the web UI has no time-based rollup
beyond the 90-day cost heatmap, and there is no monthly view anywhere.

## Goals

- New `/summary` page with two views: **Daily** and **Monthly**.
- Each row shows: sessions, input tokens, output tokens, total tokens, cost.
- Drill-down: click a day / month to see the per-project breakdown for it.
- Heatmap cells on the index page link to that day's drill-down.
- Numbers match the rest of the web UI (same data source).

## Non-goals

- Fixing cost accuracy (cache tokens, per-model pricing). Current cost is a flat
  input/output rate in `session_reader._build_session_meta`; tracked separately.
- Splitting sessions that span midnight; a session counts toward its start date
  (same rule as the heatmap).
- Changing the Markdown daily report or the TUI.

## Anti-goals

- No external dependencies, no JS chart libraries (project is stdlib-only).
- Summary numbers must not disagree with the heatmap / project list.

## Approaches considered

| Approach | Trade-off |
|---|---|
| **A. New Summary page from transcripts (chosen)** | New aggregation + page; consistent numbers, room for drill-down |
| B. Render existing `~/.daily-logs/*.md` | Cheap, but missing days and different data source (Stop hook) → mismatched numbers |
| C. Add tables to index page | No new page, but index gets heavy and no drill-down |

User picked A.

## Design

### Data (`cdl/insights/extractor.py`)

- New `daily_summary(claude_dir) -> list[dict]` and `monthly_summary(claude_dir) -> list[dict]`,
  built on one shared pass over `~/.claude/projects/*/*.jsonl` that yields
  `(local_date, project_name, meta)`. Each row:
  `{key, sessions, input_tokens, output_tokens, total_tokens, cost_usd}`, newest first.
- New `period_breakdown(period: str) -> dict | None` where `period` is `YYYY-MM-DD`
  or `YYYY-MM`: totals plus per-project rows (sorted by cost desc). Invalid
  format → `None` → 404.
- `SessionMeta` currently stores only `total_tokens`; add `input_tokens` and
  `output_tokens` fields (already computed in `_build_session_meta`).

### Routes (`cdl/insights/server.py`)

- `GET /summary` → daily view (default); `GET /summary?view=monthly` → monthly view.
- `GET /summary/{YYYY-MM-DD}` and `GET /summary/{YYYY-MM}` → breakdown page.

### Pages (`cdl/insights/_templates.py`)

```
c-daily insights   [Overview] [Summary]
Summary            (Daily) | Monthly

 Total (period shown): $12.34 · 3,456,789 tokens · 87 sessions

 Date        Sessions  Input     Output    Total     Cost
 2026-12-12     5      120,000   30,000    150,000   $0.84  ████████
 2026-12-11     3       80,000   20,000    100,000   $0.52  █████
```

- Daily view shows the last 90 days that have activity (matches heatmap window);
  monthly view shows all months.
- Inline cost bar per row: pure CSS `div` with width proportional to the
  max row cost in the table.
- Breakdown page: totals card + per-project table (project names link to the
  existing project page) + back link.
- Simple nav (`Overview` / `Summary`) added to the site header on all pages.

### Tests

- `tests/test_insights_summary.py`: aggregation by day and month, input/output
  split, breakdown filtering, invalid period → `None`, using a temp
  `claude_dir` with fixture JSONL.

## Left to the builder

- Exact CSS details, empty-state wording, tab styling.
