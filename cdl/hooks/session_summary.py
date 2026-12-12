#!/usr/bin/env python3
"""
session_summary.py — Claude Code Stop hook.

Appends a session summary record to today's raw JSONL log.

NOTE: This script is deployed as a standalone file to
~/.daily-logs/scripts/hooks/ and cannot import from the c-daily lib package.
All shared values are reproduced as local constants below.

Fix: Use Anthropic API directly (urllib / curl) instead of `claude -p`.
Calling `claude -p` inside a Stop hook starts a new Claude Code session,
which fires another Stop hook when it finishes → infinite recursion.
A plain HTTP call to the API has no hook awareness, so it is safe.
"""

from __future__ import annotations

import contextlib
import fcntl
import json
import os
import re
import sys
import urllib.request
from datetime import datetime
from pathlib import Path
from typing import Any

# text_utils.py is deployed alongside this script by `c-daily install`
sys.path.insert(0, str(Path(__file__).resolve().parent))
from text_utils import strip_system_blocks  # noqa: E402

# ---------------------------------------------------------------------------
# Local constants (mirrors lib/constants.py — update both when changing)
# ---------------------------------------------------------------------------

# Anthropic API
_API_URL = "https://api.anthropic.com/v1/messages"
_API_VERSION = "2023-06-01"
_SUMMARY_MODEL = "claude-haiku-4-5-20251001"
_SUMMARY_MAX_TOKENS = 512
_SUMMARY_MAX_MESSAGES = 40  # max message lines fed to summarization prompt

# Path segments stripped when decoding project name from transcript path
_SKIP_DIRS = frozenset(
    {
        "Desktop",
        "Documents",
        "Downloads",
        "home",
        "projects",
        "workspace",
        "src",
        "code",
        "dev",
        "work",
    }
)

# Display limits
_FIRST_MSG_PREVIEW_LEN = 100

# ---------------------------------------------------------------------------
# Setup log directory
# ---------------------------------------------------------------------------

LOG_DIR = Path(os.environ.get("C_DAILY_LOG_DIR", Path.home() / ".daily-logs"))
LOG_DIR_RAW = LOG_DIR / "raw"
LOG_DIR_RAW.mkdir(parents=True, exist_ok=True)
LOG_DIR.chmod(0o700)
LOG_DIR_RAW.chmod(0o700)

# ---------------------------------------------------------------------------
# Read hook payload from stdin
# ---------------------------------------------------------------------------

payload = json.load(sys.stdin)

ts = datetime.now().isoformat()
today = datetime.now().strftime("%Y-%m-%d")
outfile = LOG_DIR_RAW / f"{today}.jsonl"
transcript_path = payload.get("transcript_path", "")
if not isinstance(transcript_path, str):
    transcript_path = ""

# ---------------------------------------------------------------------------
# Read transcript once — entries reused by Step 1 and Step 4
# ---------------------------------------------------------------------------

transcript_entries: list[dict[str, Any]] = []
if transcript_path and os.path.exists(transcript_path):
    try:
        with open(transcript_path, encoding="utf-8") as f:
            for line in f:
                line = line.strip()
                if not line:
                    continue
                try:
                    transcript_entries.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    except Exception:
        pass

# ---------------------------------------------------------------------------
# Step 1: Extract metadata from transcript entries
# ---------------------------------------------------------------------------

first_msg = ""
turns = 0
cost_usd = None
total_tokens = 0
seen_msg_ids: set[str] = set()

for entry in transcript_entries:
    role = entry.get("type") or entry.get("role", "")
    msg_obj = entry.get("message", {})
    content = msg_obj.get("content", "") if msg_obj else entry.get("content", "")

    if role == "user" and not first_msg:
        text = ""
        if isinstance(content, list):
            for block in content:
                if isinstance(block, dict) and block.get("type") == "text":
                    text = block.get("text", "")
                    break
        elif isinstance(content, str):
            text = content
        if text:
            first_msg = strip_system_blocks(text)[:_FIRST_MSG_PREVIEW_LEN]

    if role in ("assistant", "user"):
        turns += 1

    cost_usd = (
        entry.get("costUSD") or entry.get("cost_usd") or (msg_obj or {}).get("costUSD") or cost_usd
    )

    # One API response is logged as several lines sharing the same id and usage
    msg_id = (msg_obj or {}).get("id")
    if role == "assistant" and msg_id in seen_msg_ids:
        continue
    if role == "assistant":
        if msg_id:
            seen_msg_ids.add(msg_id)
        usage = (msg_obj or {}).get("usage") or entry.get("usage") or {}
        if isinstance(usage, dict):
            total_tokens += (usage.get("input_tokens") or 0) + (usage.get("output_tokens") or 0)

# ---------------------------------------------------------------------------
# Step 2: Decode project name from transcript path
# Transcript path pattern: ~/.claude/projects/{encoded_path}/{session}.jsonl
# encoded_path: absolute project path with / replaced by -
# e.g. -Users-name-Desktop-c-daily → project name: c-daily
# ---------------------------------------------------------------------------

project_name = "unknown"
if transcript_path:
    dir_name = os.path.basename(os.path.dirname(transcript_path))
    parts = dir_name.split("-")
    project_parts = parts[3:] if len(parts) > 3 else parts
    while project_parts and project_parts[0] in _SKIP_DIRS:
        project_parts = project_parts[1:]
    if project_parts:
        project_name = "-".join(project_parts)

# ---------------------------------------------------------------------------
# Step 3: Build the base record
# ---------------------------------------------------------------------------

record: dict[str, Any] = {
    "type": "session_summary",
    "timestamp": ts,
    "project_name": project_name,
    "first_msg": first_msg or "(no message)",
    "turns": turns // 2,
    "total_tokens": total_tokens,
    "summary": f"Session: {(first_msg or '(no message)')[:60]}",
}
if cost_usd is not None:
    record["cost_usd"] = float(cost_usd)

# ---------------------------------------------------------------------------
# Step 4: Call Anthropic API for decision summary (opt-in)
#
# Sends transcript excerpts to the API, so it runs only when the user opts in
# with C_DAILY_DECISION_SUMMARY=1 and ANTHROPIC_API_KEY is set.
# Uses a plain HTTP call rather than `claude -p` to avoid triggering another
# Stop hook → infinite recursion.
# ---------------------------------------------------------------------------

api_key = os.environ.get("ANTHROPIC_API_KEY", "")
opted_in = os.environ.get("C_DAILY_DECISION_SUMMARY") == "1"
if opted_in and api_key and transcript_entries:
    try:
        messages: list[str] = []
        for entry in transcript_entries:
            role = entry.get("type") or entry.get("role", "")
            if role not in ("user", "assistant"):
                continue

            msg_obj = entry.get("message", {})
            content = msg_obj.get("content", "") if msg_obj else entry.get("content", "")
            text = ""
            if isinstance(content, list):
                for block in content:
                    if isinstance(block, dict) and block.get("type") == "text":
                        text += block["text"]
            elif isinstance(content, str):
                text = content

            if text.strip():
                messages.append(f"[{role}]: {text[:500]}")

        if messages:
            transcript_text = "\n".join(messages[:_SUMMARY_MAX_MESSAGES])
            prompt = (
                "You are summarizing a Claude Code session transcript.\n"
                "Extract the following fields in JSON"
                " (respond with JSON only, no markdown):\n"
                "- problem: the main issue or task addressed (1-2 sentences)\n"
                "- approaches: list of approaches or options considered"
                " (array, one sentence each)\n"
                "- selected: the approach that was ultimately chosen (1 sentence)\n"
                'Example: {"problem":"...","approaches":["...","..."],"selected":"..."}\n\n'
                f"Transcript:\n{transcript_text}"
            )

            api_body = json.dumps(
                {
                    "model": _SUMMARY_MODEL,
                    "max_tokens": _SUMMARY_MAX_TOKENS,
                    "messages": [{"role": "user", "content": prompt}],
                }
            )

            req = urllib.request.Request(
                _API_URL,
                data=api_body.encode(),
                headers={
                    "Content-Type": "application/json",
                    "x-api-key": api_key,
                    "anthropic-version": _API_VERSION,
                },
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=30) as response:
                raw_response = response.read().decode()

            resp = json.loads(raw_response)
            raw_text = ""
            for block in resp.get("content", []):
                if block.get("type") == "text":
                    raw_text += block["text"]
            m = re.search(r"\{.*?\}", raw_text, re.DOTALL)
            if m:
                with contextlib.suppress(json.JSONDecodeError):
                    record["decision_summary"] = json.loads(m.group())
    except Exception:
        pass  # decision_summary is optional; never block the main write

# ---------------------------------------------------------------------------
# Step 5: Append the record to today's JSONL log
# ---------------------------------------------------------------------------

fd = os.open(outfile, os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
os.fchmod(fd, 0o600)
with os.fdopen(fd, "a", encoding="utf-8") as f:
    fcntl.flock(f.fileno(), fcntl.LOCK_EX)
    f.write(json.dumps(record, ensure_ascii=False) + "\n")
