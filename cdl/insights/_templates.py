"""
insights/_templates.py - HTML/CSS generation for the web UI.

All functions return complete HTML strings. No external dependencies.
"""

from __future__ import annotations

import html as _html_lib
from datetime import date, datetime as _dt, timedelta
from typing import Any
from urllib.parse import quote


# ---------------------------------------------------------------------------
# CSS
# ---------------------------------------------------------------------------

_CSS = """
*, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

/* Shopify admin (Polaris-like) light theme */
:root {
  --bg:        #f1f1f1;
  --surface:   #ffffff;
  --surface2:  #f7f7f7;
  --border:    #ebebeb;
  --text:      #303030;
  --muted:     #616161;
  --subtle:    #8a8a8a;
  --accent:    #005bd3;
  --green:     #29845a;
  --topbar:    #1a1a1a;
  --sidebar:   #ebebeb;

  /* Polaris-style card edge: hairline border, slightly darker bottom */
  --card-border: rgba(0,0,0,.08);
  --card-border-bottom: rgba(0,0,0,.14);
  --card-shadow: 0 1px 0 0 rgba(26,26,26,.07);
  /* Polaris-style secondary button bevel */
  --btn-shadow:
    inset 0 -1px 0 0 #b5b5b5,
    inset 0 0 0 1px rgba(0,0,0,.10),
    inset 0 .5px 0 1.5px #fff;

  --h0: #ebebeb;
  --h1: #c1f0d0;
  --h2: #7ee0a0;
  --h3: #29845a;
  --h4: #0c5132;
}

body {
  background: var(--bg);
  color: var(--text);
  font-family: "Inter", -apple-system, BlinkMacSystemFont, "San Francisco", "Segoe UI", Roboto, sans-serif;
  font-size: 13px;
  line-height: 20px;
  min-height: 100vh;
  -webkit-font-smoothing: antialiased;
}

a { color: var(--accent); text-decoration: none; }
a:hover { text-decoration: underline; }
:focus-visible { outline: 2px solid var(--accent); outline-offset: 1px; border-radius: 6px; }

/* App shell: top bar + sidebar + content */
.topbar {
  position: sticky; top: 0; z-index: 10;
  height: 56px;
  background: var(--topbar);
  display: flex;
  align-items: center;
  padding: 0 16px;
  gap: 10px;
}
.brand-name { font-weight: 650; font-size: 14px; color: #fff; letter-spacing: -.01em; }

.shell { display: flex; min-height: calc(100vh - 56px); }
.sidebar {
  width: 240px;
  flex-shrink: 0;
  background: var(--sidebar);
  padding: 12px;
}
.sidebar .nav { display: flex; flex-direction: column; gap: 2px; position: sticky; top: 68px; }
.sidebar .nav a {
  color: var(--text);
  font-weight: 550;
  padding: 6px 10px;
  border-radius: 8px;
}
.sidebar .nav a:hover { background: #e3e3e3; text-decoration: none; }
.sidebar .nav a.active { background: var(--surface); font-weight: 650; }
.content { flex: 1; min-width: 0; }

/* Page header */
.site-header {
  max-width: 1000px;
  margin: 0 auto;
  padding: 24px 24px 0;
  display: flex;
  align-items: center;
  gap: 8px;
}
.site-header h1 {
  font-size: 20px;
  line-height: 28px;
  font-weight: 700;
  letter-spacing: -.02em;
  color: var(--text);
}
.site-header .back {
  font-size: 12px;
  font-weight: 550;
  color: var(--text);
  padding: 4px 10px;
  border-radius: 8px;
  background: var(--surface);
  box-shadow: var(--btn-shadow);
}
.site-header .back:hover { background: #fafafa; text-decoration: none; }
.site-header .back:active { box-shadow: inset 0 1px 1px rgba(0,0,0,.15); }

main { max-width: 1000px; margin: 0 auto; padding: 16px 24px 48px; }

/* Card */
section {
  background: var(--surface);
  border-radius: 12px;
  border: 1px solid var(--card-border);
  border-bottom-color: var(--card-border-bottom);
  box-shadow: var(--card-shadow);
  margin-bottom: 16px;
  overflow: hidden;
}
section h2 {
  font-size: 13px;
  font-weight: 650;
  color: var(--text);
  padding: 12px 16px;
}
section > .calendar-wrap,
section > .messages,
section > .empty { margin: 0 16px 16px; }
section > .stat-cards {
  border-radius: 0;
  border: 0;
  border-top: 1px solid var(--border);
  box-shadow: none;
  margin: 0;
}

/* Summary tabs (Polaris segmented) */
.tabs { display: flex; gap: 2px; margin-bottom: 12px; }
.tab {
  padding: 4px 10px;
  border-radius: 8px;
  color: var(--muted);
  font-weight: 550;
}
.tab:hover { background: #e3e3e3; color: var(--text); text-decoration: none; }
.tab.active { background: var(--surface); color: var(--text); box-shadow: var(--btn-shadow); }
.bar-cell { width: 22%; }
.cost-bar { height: 6px; border-radius: 3px; background: var(--h3); }
a.day { display: block; }

/* Calendar heatmap */
.calendar-wrap { overflow-x: auto; }
.calendar {
  display: inline-grid;
  grid-template-rows: repeat(7, 12px);
  grid-auto-flow: column;
  grid-auto-columns: 12px;
  gap: 3px;
  padding: 0 0 8px;
}
.day {
  width: 12px; height: 12px;
  border-radius: 3px;
  background: var(--h0);
  cursor: default;
}
.day.level-1 { background: var(--h1); }
.day.level-2 { background: var(--h2); }
.day.level-3 { background: var(--h3); }
.day.level-4 { background: var(--h4); }
.day.empty   { background: transparent; }

.legend {
  display: flex;
  align-items: center;
  gap: 4px;
  font-size: 11px;
  color: var(--subtle);
}
.legend-cell {
  width: 12px; height: 12px; border-radius: 3px;
  background: var(--h0);
}
.legend-cell.l1 { background: var(--h1); }
.legend-cell.l2 { background: var(--h2); }
.legend-cell.l3 { background: var(--h3); }
.legend-cell.l4 { background: var(--h4); }

/* Table (Polaris IndexTable-like, flush to card edges) */
.data-table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
}
.data-table th {
  text-align: left;
  padding: 6px 12px;
  color: var(--muted);
  font-size: 12px;
  font-weight: 550;
  background: var(--surface2);
  border-top: 1px solid var(--border);
  border-bottom: 1px solid var(--border);
  white-space: nowrap;
}
.data-table td {
  padding: 8px 12px;
  border-bottom: 1px solid var(--border);
  vertical-align: top;
  white-space: nowrap;
}
.data-table th:first-child, .data-table td:first-child { padding-left: 16px; }
.data-table th:last-child,  .data-table td:last-child  { padding-right: 16px; }
.data-table th.num, .data-table .num { text-align: right; font-variant-numeric: tabular-nums; }
.data-table tr:last-child td { border-bottom: none; }
.data-table tbody tr:hover td { background: #fafafa; }
.data-table .muted { color: var(--muted); }
.data-table td a { color: var(--text); font-weight: 550; }
.data-table td.muted { white-space: normal; min-width: 240px; }
.data-table td.muted a { font-weight: 450; }

/* Stat cards: one card split by hairlines (Shopify analytics bar) */
.stat-cards {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(150px, 1fr));
  background: var(--surface);
  border-radius: 12px;
  border: 1px solid var(--card-border);
  border-bottom-color: var(--card-border-bottom);
  box-shadow: var(--card-shadow);
  margin-bottom: 16px;
  overflow: hidden;
}
.stat-card {
  padding: 12px 16px;
  box-shadow: -1px 0 0 0 var(--border), 0 -1px 0 0 var(--border);
}
.stat-card .label { font-size: 12px; font-weight: 550; color: var(--muted); }
.stat-card .value {
  font-size: 20px;
  line-height: 28px;
  font-weight: 650;
  letter-spacing: -.02em;
  color: var(--text);
  font-variant-numeric: tabular-nums;
}
.stat-card .value.green { color: var(--text); }

/* Empty state */
.empty { color: var(--muted); font-size: 13px; padding: 24px 0; text-align: center; }
main > .empty {
  background: var(--surface);
  border-radius: 12px;
  border: 1px solid var(--card-border);
  border-bottom-color: var(--card-border-bottom);
  box-shadow: var(--card-shadow);
}

/* Session detail */
.session-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 24px;
  margin-bottom: 16px;
  padding: 12px 16px;
  background: var(--surface);
  border-radius: 12px;
  border: 1px solid var(--card-border);
  border-bottom-color: var(--card-border-bottom);
  box-shadow: var(--card-shadow);
  font-size: 13px;
}
.session-meta span { color: var(--muted); }
.session-meta span strong { color: var(--text); font-weight: 600; font-variant-numeric: tabular-nums; }

.messages { display: flex; flex-direction: column; gap: 16px; }

.msg {
  display: flex;
  flex-direction: column;
  max-width: 72%;
}
.msg.user      { align-self: flex-end;   align-items: flex-end; }
.msg.assistant { align-self: flex-start; align-items: flex-start; }

.msg-meta {
  font-size: 12px;
  font-weight: 600;
  display: flex;
  gap: 8px;
  align-items: baseline;
  margin-bottom: 4px;
  color: var(--text);
}
.msg-meta .ts { font-weight: 400; color: var(--subtle); font-variant-numeric: tabular-nums; }

.msg-bubble {
  padding: 10px 14px;
  font-size: 13px;
  line-height: 1.65;
  white-space: pre-wrap;
  word-break: break-word;
  overflow-x: auto;
  color: var(--text);
}

.msg.user .msg-bubble {
  background: #f0f5ff;
  border-radius: 12px 12px 4px 12px;
  box-shadow: inset 0 0 0 1px #d4e2fb;
}
.msg.assistant .msg-bubble {
  background: var(--surface2);
  border-radius: 12px 12px 12px 4px;
  box-shadow: inset 0 0 0 1px var(--border);
}

/* Diff view */
.diff-list { display: flex; flex-direction: column; gap: 16px; }
.diff-block {
  border-radius: 8px;
  box-shadow: inset 0 0 0 1px #e3e3e3;
  overflow: hidden;
  font-family: 'SFMono-Regular', Consolas, 'Liberation Mono', monospace;
  font-size: 12px;
}
.diff-file-header {
  background: var(--surface2);
  padding: 8px 14px;
  color: var(--text);
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 8px;
  border-bottom: 1px solid var(--border);
}
.diff-badge {
  font-size: 11px;
  padding: 1px 6px;
  border-radius: 4px;
  background: var(--surface);
  color: var(--muted);
  border: 1px solid var(--border);
  font-weight: 400;
}
.diff-body { overflow-x: auto; }
.diff-line {
  padding: 1px 14px;
  white-space: pre;
  line-height: 1.6;
  display: block;
}
.diff-line.diff-added   { background: #edfdf3; color: #0c5132; }
.diff-line.diff-removed { background: #fff1f0; color: #8e1f0b; }
.diff-line.diff-hunk    { background: #f0f5ff; color: var(--accent); }
.diff-line.diff-header  { color: var(--muted); }
.diff-line.diff-context { color: var(--text); }
.diff-empty { color: var(--muted); font-size: 13px; padding: 16px 0; }

/* Inline diff (within conversation) */
.inline-diff {
  align-self: flex-start;
  max-width: 90%;
  margin-top: -8px;
}
.diff-summary {
  padding: 4px 14px 6px;
  font-size: 12px;
  color: var(--muted);
  background: var(--surface2);
  border-bottom: 1px solid var(--border);
}
.diff-dot   { color: var(--green); }
.diff-tool  { color: var(--text); font-weight: 600; }
.diff-path  { color: var(--muted); }

@media (max-width: 768px) {
  .shell { flex-direction: column; }
  .sidebar { width: auto; padding: 8px 12px; }
  .sidebar .nav { flex-direction: row; position: static; }
  .site-header, main { padding-left: 16px; padding-right: 16px; }
}
"""


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

_ROLE_LABELS = {"user": "You", "assistant": "Claude", "tool_result": "Tool Result"}


def _page(title: str, body: str, active: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>{_html_lib.escape(title)} — c-daily</title>
  <style>{_CSS}</style>
</head>
<body>
<header class="topbar">
  <span class="brand-name">c-daily</span>
</header>
<div class="shell">
  <aside class="sidebar">{_nav(active)}</aside>
  <div class="content">
{body}
  </div>
</div>
</body>
</html>"""


def _nav(active: str) -> str:
    links = [("overview", "/", "Overview"), ("summary", "/summary", "Summary")]
    items = "".join(
        f'<a class="{"active" if key == active else ""}" href="{href}">{label}</a>'
        for key, href, label in links
    )
    return f'<nav class="nav">{items}</nav>'


def _fmt_tokens(n: int) -> str:
    return f"{n:,}" if n else "—"


def _fmt_count(n: int) -> str:
    return f"{n:,}"


def _fmt_cost(v: float) -> str:
    return f"${v:.4f}"


def _cost_to_level(cost: float) -> int:
    if cost <= 0:
        return 0
    if cost < 0.01:
        return 1
    if cost < 0.05:
        return 2
    if cost < 0.20:
        return 3
    return 4


# ---------------------------------------------------------------------------
# Calendar heatmap
# ---------------------------------------------------------------------------

def _build_calendar(heatmap: dict[str, float], days: int = 90) -> str:
    today = date.today()
    end = today
    start = end - timedelta(days=days - 1)

    # Align calendar_start to Sunday (Python weekday: 0=Mon, 6=Sun)
    days_since_sunday = (start.weekday() + 1) % 7
    cal_start = start - timedelta(days=days_since_sunday)

    # Align cal_end to Saturday
    days_to_saturday = (5 - today.weekday()) % 7
    cal_end = today + timedelta(days=days_to_saturday)

    cells: list[str] = []
    current = cal_start
    while current <= cal_end:
        if current < start or current > today:
            cells.append('<div class="day empty"></div>')
        else:
            ds = current.isoformat()
            cost = heatmap.get(ds, 0.0)
            level = _cost_to_level(cost)
            tip = f"{ds}: {_fmt_cost(cost)}" if cost > 0 else ds
            if cost > 0:
                cells.append(
                    f'<a class="day level-{level}" title="{tip}" href="/summary/{ds}"></a>'
                )
            else:
                cells.append(f'<div class="day level-{level}" title="{tip}"></div>')
        current += timedelta(days=1)

    legend = (
        '<div class="legend">'
        '<span>Less</span>'
        '<div class="legend-cell"></div>'
        '<div class="legend-cell l1"></div>'
        '<div class="legend-cell l2"></div>'
        '<div class="legend-cell l3"></div>'
        '<div class="legend-cell l4"></div>'
        '<span>More</span>'
        '</div>'
    )

    return (
        '<div class="calendar-wrap">'
        f'<div class="calendar">{"".join(cells)}</div>'
        f'{legend}'
        '</div>'
    )


# ---------------------------------------------------------------------------
# Index page
# ---------------------------------------------------------------------------

def index_html(heatmap: dict[str, float], projects: list[dict[str, Any]]) -> str:
    calendar_html = _build_calendar(heatmap)

    if projects:
        rows = []
        for p in projects:
            name = p["name"]
            href = f"/project/{quote(name)}"
            rows.append(
                f'<tr>'
                f'<td><a href="{href}">{_html_lib.escape(name)}</a></td>'
                f'<td class="num">{_fmt_count(p["sessions"])}</td>'
                f'<td class="num">{_fmt_count(p["turns"])}</td>'
                f'<td class="num">{_fmt_count(p["files_edited"])}</td>'
                f'<td class="num">{_fmt_count(p["commands_run"])}</td>'
                f'<td class="num">{_fmt_tokens(p["total_tokens"])}</td>'
                f'<td class="num">{_fmt_cost(p["cost_usd"])}</td>'
                f'<td class="muted">{p["last_active"]}</td>'
                f'</tr>'
            )
        table = (
            '<table class="data-table">'
            '<thead><tr>'
            '<th>Project</th><th class="num">Sessions</th><th class="num">Turns</th>'
            '<th class="num">Files Edited</th><th class="num">Commands</th>'
            '<th class="num">Tokens</th><th class="num">Cost</th><th>Last Active</th>'
            '</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody>'
            '</table>'
        )
    else:
        table = '<p class="empty">No projects found in ~/.claude/projects/</p>'

    body = """
<header class="site-header">
  <h1>Overview</h1>
</header>
<main>
  <section>
    <h2>Activity — last 90 days</h2>
    {calendar}
  </section>
  <section>
    <h2>Projects</h2>
    {table}
  </section>
</main>""".format(calendar=calendar_html, table=table)

    return _page("Overview", body, "overview")


# ---------------------------------------------------------------------------
# Project detail page
# ---------------------------------------------------------------------------

def project_html(detail: dict[str, Any]) -> str:
    name = detail["name"]
    st = detail["stats"]

    cards = (
        '<div class="stat-cards">'
        f'<div class="stat-card"><div class="label">Sessions</div><div class="value">{_fmt_count(st["sessions"])}</div></div>'
        f'<div class="stat-card"><div class="label">Turns</div><div class="value">{_fmt_count(st["turns"])}</div></div>'
        f'<div class="stat-card"><div class="label">Files Edited</div><div class="value">{_fmt_count(st["files_edited"])}</div></div>'
        f'<div class="stat-card"><div class="label">Commands Run</div><div class="value">{_fmt_count(st["commands_run"])}</div></div>'
        f'<div class="stat-card"><div class="label">Tokens</div><div class="value">{_fmt_tokens(st["total_tokens"])}</div></div>'
        f'<div class="stat-card"><div class="label">Total Cost</div><div class="value green">{_fmt_cost(st["cost_usd"])}</div></div>'
        '</div>'
    )

    if detail["sessions"]:
        rows = []
        for s in detail["sessions"]:
            href = f'/project/{quote(name)}/session/{s["session_id"]}'
            first_msg = _html_lib.escape(s["first_msg"])
            rows.append(
                f'<tr style="cursor:pointer" onclick="location.href=\'{_html_lib.escape(href)}\'">'
                f'<td>{s["date"]}</td>'
                f'<td>{s["time"]}</td>'
                f'<td class="muted"><a href="{href}">{first_msg}</a></td>'
                f'<td class="num">{_fmt_count(s["turns"])}</td>'
                f'<td class="num">{_fmt_count(s["files_edited"])}</td>'
                f'<td class="num">{_fmt_count(s["commands_run"])}</td>'
                f'<td class="num">{_fmt_tokens(s["total_tokens"])}</td>'
                f'<td class="num">{_fmt_cost(s["cost_usd"])}</td>'
                f'</tr>'
            )
        table = (
            '<table class="data-table">'
            '<thead><tr>'
            '<th>Date</th><th>Time</th><th>First Message</th>'
            '<th class="num">Turns</th><th class="num">Files</th><th class="num">Cmds</th>'
            '<th class="num">Tokens</th><th class="num">Cost</th>'
            '</tr></thead>'
            f'<tbody>{"".join(rows)}</tbody>'
            '</table>'
        )
    else:
        table = '<p class="empty">No sessions found.</p>'

    body = """
<header class="site-header">
  <a class="back" href="/">← All projects</a>
  <h1>{name}</h1>
</header>
<main>
  {cards}
  <section>
    <h2>Sessions</h2>
    {table}
  </section>
</main>""".format(name=_html_lib.escape(name), cards=cards, table=table)

    return _page(_html_lib.escape(name), body, "overview")


# ---------------------------------------------------------------------------
# Session detail page
# ---------------------------------------------------------------------------

def _render_inline_diff(edit: "Any") -> str:
    """Render a single Edit/Write operation as an inline diff block."""
    file_path = _html_lib.escape(edit.get("file_path", ""))
    tool = _html_lib.escape(edit.get("tool", ""))
    diff_lines = edit.get("diff_lines", [])

    n_add = sum(1 for d in diff_lines if d.get("type") == "added")
    n_rem = sum(1 for d in diff_lines if d.get("type") == "removed")
    summary = f"Added <strong>{n_add}</strong> lines, removed <strong>{n_rem}</strong> lines"

    line_htmls: list[str] = []
    for dl in diff_lines:
        dtype = dl.get("type", "context")
        if dtype == "header":
            continue
        text = _html_lib.escape(dl.get("text", ""))
        if dtype == "added":
            prefix = "+"
            css = "diff-added"
        elif dtype == "removed":
            prefix = "-"
            css = "diff-removed"
        elif dtype == "hunk":
            prefix = " "
            css = "diff-hunk"
        else:
            prefix = " "
            css = "diff-context"
        line_htmls.append(f'<span class="diff-line {css}">{prefix}{text}</span>')

    return (
        f'<div class="diff-block inline-diff">'
        f'<div class="diff-file-header">'
        f'<span class="diff-dot">\u25cf</span> '
        f'<span class="diff-tool">{tool}</span>(<span class="diff-path">{file_path}</span>)'
        f'</div>'
        f'<div class="diff-summary">{summary}</div>'
        f'<div class="diff-body">{"".join(line_htmls)}</div>'
        f'</div>'
    )


def session_html(project_name: str, meta: "Any", diffs: "list[Any] | None" = None) -> str:
    """Render a full session transcript as a chat view with inline diffs."""
    local_dt = None
    if meta.start_time is not None:
        dt = meta.start_time
        if dt.tzinfo:
            dt = dt.astimezone().replace(tzinfo=None)
        local_dt = dt

    date_str = local_dt.strftime("%Y-%m-%d") if local_dt else "—"
    time_str = local_dt.strftime("%H:%M") if local_dt else "—"
    project_href = f"/project/{quote(project_name)}"

    session_meta_html = (
        '<div class="session-meta">'
        f'<span>Date: <strong>{date_str} {time_str}</strong></span>'
        f'<span>Turns: <strong>{_fmt_count(meta.turns)}</strong></span>'
        f'<span>Tokens: <strong>{_fmt_tokens(meta.total_tokens)}</strong></span>'
        f'<span>Cost: <strong>{_fmt_cost(meta.cost_usd)}</strong></span>'
        '</div>'
    )

    # Group diffs by timestamp so they can be injected inline
    diffs_by_ts: dict[str, list[Any]] = {}
    for d in (diffs or []):
        ts = d.get("timestamp", "")
        diffs_by_ts.setdefault(ts, []).append(d)
    emitted_ts: set[str] = set()

    msg_blocks: list[str] = []
    for msg in meta.messages:
        role = msg.role
        if role == "tool_result":
            continue
        label = _ROLE_LABELS.get(role, role)
        ts_str = ""
        if msg.timestamp:
            try:
                t = _dt.fromisoformat(msg.timestamp.replace("Z", "+00:00"))
                t = t.astimezone().replace(tzinfo=None)
                ts_str = t.strftime("%H:%M:%S")
            except Exception:
                pass
        ts_html = f'<span class="ts">{ts_str}</span>' if ts_str else ""
        body = _html_lib.escape(msg.content)
        msg_blocks.append(
            f'<div class="msg {role}">'
            f'<div class="msg-meta"><span>{label}</span>{ts_html}</div>'
            f'<div class="msg-bubble">{body}</div>'
            f'</div>'
        )

        if role == "assistant" and msg.timestamp in diffs_by_ts and msg.timestamp not in emitted_ts:
            for edit in diffs_by_ts[msg.timestamp]:
                msg_blocks.append(_render_inline_diff(edit))
            emitted_ts.add(msg.timestamp)

    messages_html = (
        f'<div class="messages">{"".join(msg_blocks)}</div>'
        if msg_blocks
        else '<p class="empty">No messages found.</p>'
    )

    body = """
<header class="site-header">
  <a class="back" href="{project_href}">← {project_name}</a>
  <h1>{date_str} {time_str}</h1>
</header>
<main>
  {meta}
  <section>
    <h2>Conversation</h2>
    {messages}
  </section>
</main>""".format(
        project_href=project_href,
        project_name=_html_lib.escape(project_name),
        date_str=date_str,
        time_str=time_str,
        meta=session_meta_html,
        messages=messages_html,
    )

    return _page(f"{_html_lib.escape(project_name)} / {date_str}", body, "overview")


# ---------------------------------------------------------------------------
# Summary pages
# ---------------------------------------------------------------------------

def _totals_cards(t: dict[str, Any]) -> str:
    cards = [
        ("Sessions", _fmt_count(t["sessions"]), ""),
        ("Input Tokens", _fmt_tokens(t["input_tokens"]), ""),
        ("Output Tokens", _fmt_tokens(t["output_tokens"]), ""),
        ("Total Tokens", _fmt_tokens(t["total_tokens"]), ""),
        ("Total Cost", _fmt_cost(t["cost_usd"]), " green"),
    ]
    return (
        '<div class="stat-cards">'
        + "".join(
            f'<div class="stat-card"><div class="label">{label}</div>'
            f'<div class="value{cls}">{value}</div></div>'
            for label, value, cls in cards
        )
        + "</div>"
    )


def _token_cells(r: dict[str, Any]) -> str:
    return (
        f'<td class="num">{_fmt_count(r["sessions"])}</td>'
        f'<td class="num">{_fmt_tokens(r["input_tokens"])}</td>'
        f'<td class="num">{_fmt_tokens(r["output_tokens"])}</td>'
        f'<td class="num">{_fmt_tokens(r["total_tokens"])}</td>'
        f'<td class="num">{_fmt_cost(r["cost_usd"])}</td>'
    )


_TOKEN_HEADERS = (
    '<th class="num">Sessions</th><th class="num">Input</th>'
    '<th class="num">Output</th><th class="num">Total</th><th class="num">Cost</th>'
)


def summary_html(rows: list[dict[str, Any]], view: str) -> str:
    """Render the daily or monthly summary table."""
    monthly = view == "monthly"
    tabs = (
        '<div class="tabs">'
        f'<a class="tab{"" if monthly else " active"}" href="/summary">Daily</a>'
        f'<a class="tab{" active" if monthly else ""}" href="/summary?view=monthly">Monthly</a>'
        "</div>"
    )

    if rows:
        totals = {
            k: sum(r[k] for r in rows)
            for k in ("sessions", "input_tokens", "output_tokens", "total_tokens", "cost_usd")
        }
        max_cost = max(r["cost_usd"] for r in rows)
        trs = []
        for r in rows:
            pct = r["cost_usd"] / max_cost * 100 if max_cost > 0 else 0
            key = _html_lib.escape(r["key"])
            trs.append(
                "<tr>"
                f'<td><a href="/summary/{key}">{key}</a></td>'
                f"{_token_cells(r)}"
                f'<td class="bar-cell"><div class="cost-bar" style="width:{pct:.0f}%"></div></td>'
                "</tr>"
            )
        content = (
            _totals_cards(totals)
            + '<table class="data-table"><thead><tr>'
            + f'<th>{"Month" if monthly else "Date"}</th>{_TOKEN_HEADERS}<th></th>'
            + f'</tr></thead><tbody>{"".join(trs)}</tbody></table>'
        )
    else:
        content = '<p class="empty">No sessions in this period.</p>'

    title = "Monthly" if monthly else "Daily — last 90 days"
    body = f"""
<header class="site-header">
  <h1>Summary</h1>
</header>
<main>
  {tabs}
  <section>
    <h2>{title}</h2>
    {content}
  </section>
</main>"""
    return _page("Summary", body, "summary")


def breakdown_html(breakdown: dict[str, Any]) -> str:
    """Render per-project totals for one day or month."""
    period = _html_lib.escape(breakdown["period"])
    back = "/summary?view=monthly" if breakdown["kind"] == "month" else "/summary"

    if breakdown["projects"]:
        trs = "".join(
            "<tr>"
            f'<td><a href="/project/{quote(p["name"])}">{_html_lib.escape(p["name"])}</a></td>'
            f"{_token_cells(p)}"
            "</tr>"
            for p in breakdown["projects"]
        )
        table = (
            '<table class="data-table"><thead><tr>'
            f"<th>Project</th>{_TOKEN_HEADERS}"
            f"</tr></thead><tbody>{trs}</tbody></table>"
        )
    else:
        table = '<p class="empty">No sessions in this period.</p>'

    body = f"""
<header class="site-header">
  <a class="back" href="{back}">← Summary</a>
  <h1>{period}</h1>
</header>
<main>
  {_totals_cards(breakdown["totals"])}
  <section>
    <h2>By project</h2>
    {table}
  </section>
</main>"""
    return _page(f"Summary {period}", body, "summary")


# ---------------------------------------------------------------------------
# 404
# ---------------------------------------------------------------------------

def not_found_html(path: str) -> str:
    body = f"""
<header class="site-header">
  <a class="back" href="/">← Back</a>
  <h1>Not found</h1>
</header>
<main>
  <p class="empty">No page at <code>{_html_lib.escape(path)}</code></p>
</main>"""
    return _page("Not found", body)
