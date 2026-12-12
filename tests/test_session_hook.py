"""
tests/test_session_hook.py
Runs the Stop hook script as Claude Code would (stdin payload) in a temp dir.
"""

from __future__ import annotations

import json
import os
import shutil
import socket
import subprocess
import sys
import threading
from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent


@pytest.fixture
def hook(tmp_path):
    # Mirror the deployed layout: hook script with text_utils.py alongside
    d = tmp_path / "hooks"
    d.mkdir()
    shutil.copy(REPO / "cdl" / "hooks" / "session_summary.py", d)
    shutil.copy(REPO / "cdl" / "text_utils.py", d)
    return d / "session_summary.py"


@pytest.fixture
def proxy():
    """A local socket that records whether anything tried to connect through it."""
    srv = socket.socket()
    srv.bind(("127.0.0.1", 0))
    srv.listen()
    srv.settimeout(5)
    hits: list[bytes] = []

    def accept():
        try:
            conn, _ = srv.accept()
            hits.append(conn.recv(1024))
            conn.close()
        except OSError:
            pass

    t = threading.Thread(target=accept, daemon=True)
    t.start()
    yield f"http://127.0.0.1:{srv.getsockname()[1]}", hits
    srv.close()


def _transcript(tmp_path: Path) -> Path:
    usage = {"input_tokens": 100, "output_tokens": 40}
    lines = [
        {"type": "user", "message": {"content": "hello"}},
        {"type": "assistant", "message": {"id": "m1", "usage": usage,
                                           "content": [{"type": "text", "text": "a"}]}},
        {"type": "assistant", "message": {"id": "m1", "usage": usage,
                                           "content": [{"type": "text", "text": "b"}]}},
    ]
    p = tmp_path / "-Users-foo-Desktop-proj" / "s.jsonl"
    p.parent.mkdir()
    p.write_text("\n".join(json.dumps(x) for x in lines))
    return p


def _run(hook: Path, tmp_path: Path, env_extra: dict[str, str]) -> dict:
    log_dir = tmp_path / "logs"
    env = {k: v for k, v in os.environ.items()
           if k not in ("ANTHROPIC_API_KEY", "C_DAILY_DECISION_SUMMARY")}
    env.update({"C_DAILY_LOG_DIR": str(log_dir), **env_extra})
    payload = json.dumps({"transcript_path": str(_transcript(tmp_path))})
    subprocess.run([sys.executable, str(hook)], input=payload, text=True, env=env,
                   check=True, timeout=30)
    (raw,) = (log_dir / "raw").glob("*.jsonl")
    return json.loads(raw.read_text().splitlines()[-1])


def test_hook_counts_each_message_id_once(hook, tmp_path):
    record = _run(hook, tmp_path, {})
    assert record["total_tokens"] == 140


def test_hook_does_not_send_transcript_without_opt_in(hook, tmp_path, proxy):
    url, hits = proxy
    _run(hook, tmp_path, {"ANTHROPIC_API_KEY": "sk-test", "HTTPS_PROXY": url,
                          "https_proxy": url})
    assert hits == []


def test_hook_sends_transcript_with_opt_in(hook, tmp_path, proxy):
    url, hits = proxy
    _run(hook, tmp_path, {"ANTHROPIC_API_KEY": "sk-test", "HTTPS_PROXY": url,
                          "https_proxy": url, "C_DAILY_DECISION_SUMMARY": "1"})
    assert hits and hits[0].startswith(b"CONNECT api.anthropic.com")
