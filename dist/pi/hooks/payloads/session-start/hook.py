#!/usr/bin/env python3
"""SessionStart hook: report project type as plain text.

Reads {"cwd": "..."} from stdin (Claude Code hook contract). Always exits 0.
Output reaches model context, so it carries no ANSI color or emoji and skips
facts the harness already provides (git branch and status, instruction files).
"""

from __future__ import annotations

import contextlib
import json
import sys
from pathlib import Path


def _read_payload() -> dict[str, object]:
    if sys.stdin.isatty():
        return {}
    try:
        payload = json.loads(sys.stdin.read() or "{}")
    except json.JSONDecodeError:
        return {}
    return payload if isinstance(payload, dict) else {}


def _read_cwd(payload: dict[str, object]) -> Path:
    pi_event = payload.get("piEvent")
    if isinstance(pi_event, dict):
        cwd = pi_event.get("cwd") or ""
    else:
        cwd = payload.get("cwd") or ""
    return Path(cwd) if isinstance(cwd, str) and cwd else Path.cwd()


def _incomplete(reason: str) -> None:
    print(f"Session context incomplete: {reason}", file=sys.stderr)


PROJECT_MARKERS = (
    ("go.mod", "Go project"),
    ("package.json", "Node.js project"),
    ("pyproject.toml", "Python project"),
    ("Cargo.toml", "Rust project"),
    ("build.gradle.kts", "JVM Gradle project"),
    ("build.gradle", "JVM Gradle project"),
    ("pom.xml", "JVM Maven project"),
)


def _show_project_hints(cwd: Path) -> None:
    for name, label in PROJECT_MARKERS:
        if (cwd / name).is_file():
            print(label)


def main() -> int:
    payload = _read_payload()
    pi_runtime = payload.get("event") == "session-start" and isinstance(
        payload.get("piEvent"), dict
    )
    try:
        cwd = _read_cwd(payload)
        if cwd.is_dir():
            output = sys.stderr if pi_runtime else sys.stdout
            with contextlib.redirect_stdout(output):
                _show_project_hints(cwd)
    except Exception as error:
        # This advisory boundary must not turn context discovery into a gate.
        _incomplete(f"{type(error).__name__}: {error}")
    if pi_runtime:
        print('{"decision":"allow"}')
    return 0


if __name__ == "__main__":
    sys.exit(main())
