"""Regression tests for the guard's fast path and bounded Git checks."""

import json
import os
import subprocess
from pathlib import Path

from git_helpers import DECIDE, HOOK


def test_canonical_non_git_skips_json_parser(tmp_path: Path) -> None:
    jq = tmp_path / "jq"
    jq.write_text('#!/bin/sh\ntouch "$MARKER"\nexit 1\n')
    jq.chmod(0o755)
    marker = tmp_path / "called"
    payload = {
        "event": "pre-tool",
        "hook": "hook/git-guardrails",
        "piEvent": {"input": {"command": "pwd"}},
    }
    result = subprocess.run(
        ["bash", str(HOOK), str(DECIDE)],
        input=json.dumps(payload, separators=(",", ":")),
        text=True,
        capture_output=True,
        env={
            **os.environ,
            "PATH": f"{tmp_path}:{os.environ['PATH']}",
            "MARKER": str(marker),
        },
        timeout=8,
    )
    assert result.returncode == 0
    assert not marker.exists()


def test_hung_git_blocks_cleanup_before_hook_deadline(tmp_path: Path) -> None:
    git = tmp_path / "git"
    git.write_text("#!/bin/sh\nexec sleep 20\n")
    git.chmod(0o755)
    payload = {"tool_input": {"command": "git branch -D example"}, "cwd": str(tmp_path)}
    result = subprocess.run(
        ["bash", str(HOOK), str(DECIDE)],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        env={
            **os.environ,
            "PATH": f"{tmp_path}:{os.environ['PATH']}",
            "CLAUDE_HOOK_CONFIG": "/nonexistent",
        },
        timeout=8,
    )
    assert result.returncode == 2
    assert "timed out" in result.stderr


def test_canonical_identity_does_not_hide_git_command() -> None:
    payload = {
        "event": "pre-tool",
        "hook": "hook/git-guardrails",
        "piEvent": {"input": {"command": "g\\it reset --hard"}},
    }
    result = subprocess.run(
        ["bash", str(HOOK), str(DECIDE)],
        input=json.dumps(payload, separators=(",", ":")),
        text=True,
        capture_output=True,
        timeout=8,
    )
    assert json.loads(result.stdout)["decision"] == "deny"


def test_multiple_git_calls_share_verification_budget(
    clone: Path, tmp_path: Path
) -> None:
    import shutil

    real_git = shutil.which("git")
    assert real_git
    git = tmp_path / "git"
    git.write_text(f'#!/bin/sh\nsleep 1\nexec "{real_git}" "$@"\n')
    git.chmod(0o755)
    payload = {
        "tool_input": {"command": "git branch -D fast-forwarded"},
        "cwd": str(clone),
    }
    result = subprocess.run(
        ["bash", str(HOOK), str(DECIDE)],
        input=json.dumps(payload),
        text=True,
        capture_output=True,
        env={
            **os.environ,
            "PATH": f"{tmp_path}:{os.environ['PATH']}",
            "CLAUDE_HOOK_CONFIG": "/nonexistent",
        },
        timeout=9,
    )
    assert result.returncode == 2
    assert "timed out" in result.stderr
