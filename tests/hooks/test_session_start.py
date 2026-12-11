"""SessionStart hook tests."""

from __future__ import annotations

import json
import os
import select
import subprocess
import sys
from pathlib import Path

import pytest

HOOK = (
    Path(__file__).resolve().parent.parent.parent
    / "src"
    / "hooks"
    / "session-start"
    / "hook.py"
)


def _run(payload: dict | None, cwd: Path | None = None) -> tuple[int, str, str]:
    body = "" if payload is None else json.dumps(payload)
    proc = subprocess.run(
        [sys.executable, str(HOOK)],
        input=body,
        capture_output=True,
        text=True,
        cwd=cwd or HOOK.parent,
        timeout=60,
    )
    return proc.returncode, proc.stdout, proc.stderr


def test_valid_cwd_exits_zero(tmp_path: Path) -> None:
    code, _, _ = _run({"cwd": str(tmp_path)})
    assert code == 0


def test_empty_payload_exits_zero(tmp_path: Path) -> None:
    code, _, _ = _run({}, cwd=tmp_path)
    assert code == 0


def test_invalid_cwd_exits_zero(tmp_path: Path) -> None:
    """Non-existent cwd must not abort the hook."""
    bogus = tmp_path / "does-not-exist"
    code, _, _ = _run({"cwd": str(bogus)})
    assert code == 0


def test_omits_git_context_and_instruction_file_hints(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    (tmp_path / "README.md").write_text("# x\n")
    (tmp_path / "CLAUDE.md").write_text("# x\n")
    code, out, _ = _run({"cwd": str(tmp_path)})
    assert code == 0
    assert out == ""


def test_project_hints_are_plain_text(tmp_path: Path) -> None:
    (tmp_path / "go.mod").write_text("module x\n")
    (tmp_path / "pyproject.toml").write_text("[project]\n")
    code, out, _ = _run({"cwd": str(tmp_path)})
    assert code == 0
    assert out.splitlines() == ["Go project", "Python project"]
    assert out.isascii()


def test_ignores_legacy_feature_list(tmp_path: Path) -> None:
    (tmp_path / "feature_list.json").write_text('[{"passes": true}]')
    (tmp_path / "claude-progress.txt").write_text("## Current Status: green\n")
    code, out, _ = _run({"cwd": str(tmp_path)})
    assert code == 0
    assert out == ""


@pytest.mark.parametrize("body", ["not json", "{", "null"])
def test_malformed_stdin_does_not_crash(body: str, tmp_path: Path) -> None:
    proc = subprocess.run(
        [sys.executable, str(HOOK)],
        input=body,
        capture_output=True,
        text=True,
        cwd=tmp_path,
        timeout=60,
    )
    assert proc.returncode == 0


@pytest.mark.parametrize("pi_runtime", [False, True])
def test_start_preserves_global_artifacts(tmp_path, monkeypatch, pi_runtime):
    monkeypatch.setenv("HOME", str(tmp_path))
    paths = [
        tmp_path / ".claude" / name
        for name in (
            "todos/old.json",
            "debug/old.log",
            "plans/old.md",
            "plans/old.md.gz",
        )
    ]
    for path in paths:
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(b"keep these bytes")
        os.utime(path, (1, 1))
    before = {path: (path.read_bytes(), path.stat().st_mtime_ns) for path in paths}
    payload = {"cwd": str(tmp_path)}
    if pi_runtime:
        payload = {"event": "session-start", "piEvent": payload}
    code, _, _ = _run(payload)
    assert code == 0
    assert {
        path: (path.read_bytes(), path.stat().st_mtime_ns) for path in paths
    } == before


def test_stdout_reaches_eof_promptly(tmp_path: Path) -> None:
    """End-to-end smoke: a caller reading stdout to EOF must not block on the
    detached cleanup subprocess. Pre-fix (os.fork()), the child inherited the
    stdout pipe and this would hang past the timeout.

    Measures from the hook process's own exit, not overall wall-clock: once
    the parent has exited, EOF on its stdout pipe depends only on kernel
    file-descriptor state (whether a detached child still holds the write end
    open), not on anything that needs to be scheduled — so a short bound
    holds under any CPU load, unlike a fixed bound on the whole run.
    """
    proc = subprocess.Popen(
        [sys.executable, str(HOOK)],
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        cwd=tmp_path,
    )
    proc.stdin.write(json.dumps({"cwd": str(tmp_path)}))
    proc.stdin.close()
    proc.wait(timeout=60)

    assert proc.returncode == 0
    # Output is empty for this bare cwd, so reading after wait() can't
    # deadlock on a full pipe buffer.
    ready, _, _ = select.select([proc.stdout], [], [], 2)
    assert ready, "stdout not at EOF within 2s of the hook process exiting"
    assert proc.stdout.read() == ""
