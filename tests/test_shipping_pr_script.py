import json
import os
import shlex
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "src/skills/shipping-pr/scripts/wait-for-ci.py"
)
SHA = "a" * 40
QUICK = {"name": "quick", "status": "COMPLETED", "conclusion": "SUCCESS"}
SLOW = {"name": "slow", "status": "COMPLETED", "conclusion": "SUCCESS"}
PENDING = {"name": "slow", "status": "IN_PROGRESS"}


def snapshot(*checks, sha=SHA):
    return json.dumps({"headRefOid": sha, "statusCheckRollup": checks})


def run_fake(tmp_path, *polls, interval="0.2", options=(), hang=False):
    # With a two-second deadline, a one-second interval leaves room for two
    # polls without racing a final subprocess against the deadline.
    gh = tmp_path / "gh"
    counter = tmp_path / "poll-count"
    cases = []
    for i, poll in enumerate(polls, 1):
        body = "exit 1" if poll is None else f"printf '%s' {shlex.quote(poll)}"
        cases.append(f"{i if i < len(polls) else '*'}) {body} ;;")
    gh.write_text(
        "#!/bin/sh\n"
        'counter="${0%/*}/poll-count"\n'
        'n=0; if [ -f "$counter" ]; then read -r n < "$counter"; fi\n'
        'n=$((n + 1)); printf "%s\\n" "$n" > "$counter"\n'
        + ("exec sleep 20\n" if hang else "")
        + 'case "$n" in\n'
        + "\n".join(cases)
        + "\nesac\n"
    )
    gh.chmod(0o755)
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "owner/repo",
            "12",
            SHA,
            "--timeout",
            "2",
            "--interval",
            interval,
            *options,
        ],
        env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"},
        capture_output=True,
        text=True,
        check=False,
        timeout=5,
    )
    return result.stdout.strip(), result.returncode, int(counter.read_text())


@pytest.mark.parametrize(
    ("checks", "expected", "code", "polls"),
    [
        ([QUICK], "passed", 0, 2),
        (
            [
                {"context": "legacy", "state": "SUCCESS"},
                {**QUICK, "conclusion": "SKIPPED"},
            ],
            "passed",
            0,
            2,
        ),
        ([{"context": "legacy", "state": "ERROR"}, PENDING], "failed", 1, 1),
        ([{**QUICK, "conclusion": "FAILURE"}], "failed", 1, 1),
        ([{"context": "legacy", "state": "PENDING"}, PENDING], "pending", 2, 1),
        ([], "no-checks", 3, 1),
        ([{**QUICK, "status": "UNKNOWN"}], "api-error", 4, 1),
        ([{"context": "legacy", "state": []}], "api-error", 4, 1),
        ([{"status": "COMPLETED", "conclusion": "SUCCESS"}], "api-error", 4, 1),
    ],
)
def test_rollup(tmp_path, checks, expected, code, polls):
    interval = "0.2" if expected in {"passed", "failed"} else "10"
    assert run_fake(tmp_path, snapshot(*checks), interval=interval) == (
        expected,
        code,
        polls,
    )


@pytest.mark.parametrize(
    "response",
    [
        "",
        "not-json",
        "{}",
        json.dumps({"headRefOid": SHA, "statusCheckRollup": None}),
        None,
    ],
)
def test_api_errors_fail_closed(tmp_path, response):
    assert run_fake(tmp_path, response, interval="10") == ("api-error", 4, 1)


def test_hung_gh_cannot_extend_deadline(tmp_path):
    assert run_fake(tmp_path, None, hang=True) == ("api-error", 4, 1)


def test_new_pending_check_prevents_early_success(tmp_path):
    status, code, polls = run_fake(
        tmp_path, snapshot(QUICK), snapshot(QUICK, PENDING), interval="1"
    )
    assert (status, code) == ("pending", 2)
    assert polls >= 2


def test_a_changed_green_check_set_needs_another_snapshot(tmp_path):
    assert run_fake(
        tmp_path, snapshot(QUICK), snapshot(QUICK, SLOW), snapshot(SLOW, QUICK)
    ) == ("passed", 0, 3)


def test_named_checks_must_appear(tmp_path):
    status, code, polls = run_fake(
        tmp_path,
        snapshot(QUICK),
        interval="1",
        options=("--require-check", "quick", "--require-check", "slow"),
    )
    assert (status, code) == ("pending", 2)
    assert polls >= 2


def test_named_check_can_appear_later(tmp_path):
    assert run_fake(
        tmp_path,
        snapshot(QUICK),
        snapshot(QUICK, SLOW),
        options=("--require-check", "slow"),
    ) == ("passed", 0, 3)


def test_transient_api_error_resets_green_streak(tmp_path):
    assert run_fake(tmp_path, snapshot(QUICK), None, snapshot(QUICK)) == (
        "passed",
        0,
        4,
    )


def test_last_poll_decides_api_error(tmp_path):
    status, code, polls = run_fake(tmp_path, snapshot(QUICK), None, interval="1")
    assert (status, code) == ("api-error", 4)
    assert polls >= 2


def test_changed_head_after_green_poll_stops_immediately(tmp_path):
    assert run_fake(
        tmp_path, snapshot(QUICK), snapshot(QUICK, sha="b" * 40), snapshot(QUICK)
    ) == ("api-error", 4, 2)


@pytest.mark.parametrize("option", ["--timeout=inf", "--interval=nan"])
def test_rejects_nonfinite_wait_limits(option):
    result = subprocess.run(
        [sys.executable, str(SCRIPT), "owner/repo", "12", SHA, option],
        capture_output=True,
        text=True,
        check=False,
    )
    assert result.returncode == 2
    assert "finite positive timeout and interval" in result.stderr
