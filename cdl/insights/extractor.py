"""
insights/extractor.py - Aggregates session data for the web UI.

Public API:
    activity_heatmap(days) -> dict[str, float]   {YYYY-MM-DD: cost_usd}
    project_list()         -> list[dict]          all projects, aggregated
    project_detail(name)   -> dict | None         single project + sessions
    daily_summary(days)    -> list[dict]          per-day cost/token totals
    monthly_summary()      -> list[dict]          per-month cost/token totals
    period_breakdown(p)    -> dict | None         per-project totals for a day/month
"""

from __future__ import annotations

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Any

from cdl.constants import CLAUDE_PROJECTS_DIR
from cdl.diff_utils import extract_edit_diffs
from cdl.models import SessionMeta
from cdl.session_reader import (
    _build_messages,
    _build_session_meta,
    decode_project_name,
    load_jsonl,
    load_session_messages,
    load_session_meta,
)


def _extract_tool_stats(records: list[dict[str, Any]]) -> tuple[set[str], int]:
    """Return (files_edited_set, commands_run) from raw JSONL records."""
    files: set[str] = set()
    cmds = 0
    for rec in records:
        if rec.get("type") != "assistant":
            continue
        content = rec.get("message", {}).get("content", [])
        if not isinstance(content, list):
            continue
        for block in content:
            if not isinstance(block, dict) or block.get("type") != "tool_use":
                continue
            name = block.get("name", "")
            inp = block.get("input", {})
            if not isinstance(inp, dict):
                continue
            if name in ("Edit", "Write"):
                fp = inp.get("file_path") or inp.get("path", "")
                if fp:
                    files.add(str(fp))
            elif name == "Bash":
                cmds += 1
    return files, cmds


def _to_local(dt: datetime) -> datetime:
    if dt.tzinfo is not None:
        return dt.astimezone().replace(tzinfo=None)
    return dt


@dataclass(frozen=True)
class _FileScan:
    """Per-transcript aggregates kept in memory so unchanged files are not re-parsed."""

    meta: SessionMeta
    files_edited: frozenset[str]
    commands_run: int


# path -> ((mtime_ns, size), scan); lives for the server process
_SCAN_CACHE: dict[Path, tuple[tuple[int, int], _FileScan | None]] = {}


def _scan_file(path: Path, project_name: str) -> _FileScan | None:
    """Return cached aggregates for one transcript, re-parsing only if it changed."""
    try:
        st = path.stat()
    except OSError:
        _SCAN_CACHE.pop(path, None)
        return None
    key = (st.st_mtime_ns, st.st_size)
    cached = _SCAN_CACHE.get(path)
    if cached is not None and cached[0] == key:
        return cached[1]

    records = load_jsonl(path)
    meta = _build_session_meta(path, records, project_name=project_name)
    scan = None
    if meta is not None:
        files, cmds = _extract_tool_stats(records)
        scan = _FileScan(meta=meta, files_edited=frozenset(files), commands_run=cmds)
    _SCAN_CACHE[path] = (key, scan)
    return scan


def _iter_scans(claude_dir: Path) -> Iterator[tuple[str, _FileScan]]:
    """Yield (project name, scan) for every readable transcript under claude_dir."""
    if not claude_dir.is_dir():
        return
    for project_path in claude_dir.iterdir():
        if not project_path.is_dir():
            continue
        proj_name = decode_project_name(project_path.name)
        for jsonl_path in project_path.glob("*.jsonl"):
            scan = _scan_file(jsonl_path, proj_name)
            if scan is not None:
                yield proj_name, scan


def _iter_sessions(claude_dir: Path) -> Iterator[tuple[date, str, SessionMeta]]:
    """Yield (local start date, project name, meta) for every session with a start time."""
    for proj_name, scan in _iter_scans(claude_dir):
        if scan.meta.start_time is not None:
            yield _to_local(scan.meta.start_time).date(), proj_name, scan.meta


def activity_heatmap(
    days: int = 90,
    claude_dir: Path = CLAUDE_PROJECTS_DIR,
) -> dict[str, float]:
    """Return {YYYY-MM-DD: cost_usd} for the last `days` days."""
    end = date.today()
    start = end - timedelta(days=days - 1)
    result: dict[str, float] = {}

    for d, _, meta in _iter_sessions(claude_dir):
        if d < start or d > end:
            continue
        ds = d.isoformat()
        result[ds] = result.get(ds, 0.0) + meta.cost_usd

    return result


def _empty_totals() -> dict[str, Any]:
    return {
        "sessions": 0,
        "input_tokens": 0,
        "output_tokens": 0,
        "total_tokens": 0,
        "cost_usd": 0.0,
    }


def _add_session(totals: dict[str, Any], meta: SessionMeta) -> None:
    totals["sessions"] += 1
    totals["input_tokens"] += meta.input_tokens
    totals["output_tokens"] += meta.output_tokens
    totals["total_tokens"] += meta.total_tokens
    totals["cost_usd"] += meta.cost_usd


def _group_rows(
    items: Iterable[tuple[str, SessionMeta]],
) -> list[dict[str, Any]]:
    """Aggregate (key, meta) pairs into summary rows sorted by key descending."""
    groups: dict[str, dict[str, Any]] = {}
    for key, meta in items:
        _add_session(groups.setdefault(key, _empty_totals()), meta)
    return [{"key": k, **groups[k]} for k in sorted(groups, reverse=True)]


def daily_summary(
    days: int = 90,
    claude_dir: Path = CLAUDE_PROJECTS_DIR,
) -> list[dict[str, Any]]:
    """Return per-day totals for the last `days` days, newest first."""
    end = date.today()
    start = end - timedelta(days=days - 1)
    return _group_rows(
        (d.isoformat(), meta)
        for d, _, meta in _iter_sessions(claude_dir)
        if start <= d <= end
    )


def monthly_summary(claude_dir: Path = CLAUDE_PROJECTS_DIR) -> list[dict[str, Any]]:
    """Return per-month (YYYY-MM) totals over all sessions, newest first."""
    return _group_rows((d.strftime("%Y-%m"), meta) for d, _, meta in _iter_sessions(claude_dir))


def _parse_period(period: str) -> str | None:
    """Return "day" or "month" for a valid YYYY-MM-DD / YYYY-MM string, else None."""
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", period):
        try:
            date.fromisoformat(period)
        except ValueError:
            return None
        return "day"
    if re.fullmatch(r"\d{4}-\d{2}", period) and 1 <= int(period[5:]) <= 12:
        return "month"
    return None


def period_breakdown(
    period: str,
    claude_dir: Path = CLAUDE_PROJECTS_DIR,
) -> dict[str, Any] | None:
    """Return totals and per-project rows for one day or month, or None."""
    kind = _parse_period(period)
    if kind is None:
        return None
    fmt = "%Y-%m-%d" if kind == "day" else "%Y-%m"

    totals = _empty_totals()
    projects: dict[str, dict[str, Any]] = {}
    for d, proj_name, meta in _iter_sessions(claude_dir):
        if d.strftime(fmt) != period:
            continue
        _add_session(totals, meta)
        _add_session(projects.setdefault(proj_name, _empty_totals()), meta)

    if not totals["sessions"]:
        return None

    rows = [{"name": name, **t} for name, t in projects.items()]
    rows.sort(key=lambda x: x["cost_usd"], reverse=True)
    return {"period": period, "kind": kind, "totals": totals, "projects": rows}


def project_list(claude_dir: Path = CLAUDE_PROJECTS_DIR) -> list[dict[str, Any]]:
    """Return all projects sorted by total cost descending."""
    if not claude_dir.is_dir():
        return []

    stats: dict[str, dict[str, Any]] = {}

    for proj_name, scan in _iter_scans(claude_dir):
        meta = scan.meta
        if proj_name not in stats:
            stats[proj_name] = {
                "name": proj_name,
                "sessions": 0,
                "turns": 0,
                "total_tokens": 0,
                "cost_usd": 0.0,
                "files_edited": set(),
                "commands_run": 0,
                "last_active": None,
            }
        s = stats[proj_name]
        s["sessions"] += 1
        s["turns"] += meta.turns
        s["total_tokens"] += meta.total_tokens
        s["cost_usd"] += meta.cost_usd

        if meta.start_time is not None:
            local_dt = _to_local(meta.start_time)
            if s["last_active"] is None or local_dt > s["last_active"]:
                s["last_active"] = local_dt

        s["files_edited"] |= scan.files_edited
        s["commands_run"] += scan.commands_run

    result = []
    for s in stats.values():
        last = s["last_active"].strftime("%Y-%m-%d") if s["last_active"] else "—"
        result.append(
            {
                "name": s["name"],
                "sessions": s["sessions"],
                "turns": s["turns"],
                "total_tokens": s["total_tokens"],
                "cost_usd": s["cost_usd"],
                "files_edited": len(s["files_edited"]),
                "commands_run": s["commands_run"],
                "last_active": last,
            }
        )
    result.sort(key=lambda x: x["cost_usd"], reverse=True)
    return result


def project_detail(
    project_name: str,
    claude_dir: Path = CLAUDE_PROJECTS_DIR,
) -> dict[str, Any] | None:
    """Return detailed stats + session list for one project, or None if not found."""
    if not claude_dir.is_dir():
        return None

    sessions: list[dict[str, Any]] = []
    agg: dict[str, Any] = {
        "sessions": 0,
        "turns": 0,
        "total_tokens": 0,
        "cost_usd": 0.0,
        "files_edited": set(),
        "commands_run": 0,
    }

    for project_path in claude_dir.iterdir():
        if not project_path.is_dir():
            continue
        if decode_project_name(project_path.name).lower() != project_name.lower():
            continue

        for jsonl_path in project_path.glob("*.jsonl"):
            records = load_jsonl(jsonl_path)
            meta = _build_session_meta(jsonl_path, records, project_name=project_name)
            if meta is None:
                continue

            local_dt = _to_local(meta.start_time) if meta.start_time else None
            files, cmds = _extract_tool_stats(records)

            sessions.append(
                {
                    "session_id": meta.session_id,
                    "date": local_dt.strftime("%Y-%m-%d") if local_dt else "—",
                    "time": local_dt.strftime("%H:%M") if local_dt else "—",
                    "first_msg": meta.first_msg,
                    "turns": meta.turns,
                    "total_tokens": meta.total_tokens,
                    "cost_usd": meta.cost_usd,
                    "files_edited": len(files),
                    "commands_run": cmds,
                }
            )

            agg["sessions"] += 1
            agg["turns"] += meta.turns
            agg["total_tokens"] += meta.total_tokens
            agg["cost_usd"] += meta.cost_usd
            agg["files_edited"] |= files
            agg["commands_run"] += cmds

    if not sessions:
        return None

    sessions.sort(key=lambda x: (x["date"], x["time"]), reverse=True)

    return {
        "name": project_name,
        "stats": {**agg, "files_edited": len(agg["files_edited"])},
        "sessions": sessions,
    }


def session_messages(
    project_name: str,
    session_id: str,
    claude_dir: Path = CLAUDE_PROJECTS_DIR,
) -> SessionMeta | None:
    """Return a SessionMeta with messages loaded for the given session, or None."""
    if not claude_dir.is_dir():
        return None
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", session_id):
        return None

    for project_path in claude_dir.iterdir():
        if not project_path.is_dir():
            continue
        if decode_project_name(project_path.name).lower() != project_name.lower():
            continue
        jsonl_path = project_path / f"{session_id}.jsonl"
        try:
            meta = load_session_meta(jsonl_path, project_name=project_name)
        except (FileNotFoundError, OSError):
            continue
        if meta is None:
            return None
        load_session_messages(meta)
        return meta

    return None


def session_data(
    project_name: str,
    session_id: str,
    claude_dir: Path = CLAUDE_PROJECTS_DIR,
) -> tuple[SessionMeta, list[dict[str, Any]]] | None:
    """Return (SessionMeta with messages, diffs) for one session in a single JSONL pass."""
    if not claude_dir.is_dir():
        return None
    if not re.fullmatch(r"[a-zA-Z0-9_-]+", session_id):
        return None

    for project_path in claude_dir.iterdir():
        if not project_path.is_dir():
            continue
        if decode_project_name(project_path.name).lower() != project_name.lower():
            continue
        jsonl_path = project_path / f"{session_id}.jsonl"
        records = load_jsonl(jsonl_path)
        if not records:
            continue
        meta = _build_session_meta(jsonl_path, records, project_name=project_name)
        if meta is None:
            return None
        meta.messages = _build_messages(records)
        meta.messages_loaded = True
        diffs = extract_edit_diffs(records)
        return meta, diffs

    return None
