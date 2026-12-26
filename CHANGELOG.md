# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Added
- Web UI: `/summary` page with daily and monthly cost/token totals (input/output split) and per-project breakdown; heatmap days link to it
- Web UI: cache per-transcript scan results so pages after the first load are fast

### Fixed
- Token and cost totals were inflated 2-3x: usage repeated across lines of the same
  API response is now counted once per message id (web UI, TUI and daily report)

### Changed
- The nightly launchd job now only generates the daily report and no longer opens it;
  re-run `cdl install` to update an existing setup
- Decision summaries (transcript excerpts sent to the Anthropic API) now require
  opting in with `C_DAILY_DECISION_SUMMARY=1`; previously any `ANTHROPIC_API_KEY`
  in the environment enabled them. Re-run `cdl install` to update the deployed hook.

### Planned
- Linux (systemd timer) support
- Automatic Git hook setup
- Weekly summary (`cdl weekly`)

## [0.2.0] - Unreleased

### Added
- `cdl tui` — browse sessions in a terminal UI
- `cdl tui session [DATE]` — browse sessions filtered by date
- `cdl tui project` — browse by project
- `cdl tui daily` — browse daily summaries
- `cdl web` — open web UI in browser
- `cdl web --port PORT` — open web UI on a specific port (default: 8765)
- `cdl version` — show version
- Short aliases: `t` → `tui`, `w` → `web`
- `uvx cdl` support for trying without installing

### Changed
- Renamed CLI from `c-daily` to `cdl`

## [0.1.0] - 2026-03-23

### Added
- `c-daily install` — sets up Claude Code hooks and launchd
- `c-daily today` — generates and opens today's daily Markdown
- `c-daily show [DATE]` — generates and opens Markdown for a specified date
- `c-daily status` — checks that hooks and launchd are working
- `c-daily raw [DATE]` — displays raw JSONL log
- `c-daily uninstall` — removes all settings
- PostToolUse hook for automatic recording of file edits and command runs
- Stop hook for automatic session summary recording
- `C_DAILY_LOG_DIR` environment variable to customize log directory
- macOS launchd auto-execution at 23:58 daily
- Homebrew Tap distribution Formula
