import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

SCRIPT = (
    Path(__file__).resolve().parents[1]
    / "src/skills/shipping-pr/scripts/wait-for-ci.py"
)
SHA = "a" * 40


@pytest.mark.parametrize(
    ("checks", "expected", "code"),
    [
        ([{"status": "COMPLETED", "conclusion": "SUCCESS"}], "passed", 0),
        (
            [{"state": "SUCCESS"}, {"status": "COMPLETED", "conclusion": "SKIPPED"}],
            "passed",
            0,
        ),
        ([{"state": "ERROR"}], "failed", 1),
        ([{"status": "COMPLETED", "conclusion": "FAILURE"}], "failed", 1),
        (
            [{"state": "PENDING"}, {"status": "IN_PROGRESS", "conclusion": ""}],
            "pending",
            2,
        ),
        ([], "no-checks", 3),
        ([{"status": "UNKNOWN"}], "api-error", 4),
        ([{"state": []}], "api-error", 4),
    ],
)
def test_rollup(tmp_path, checks, expected, code):
    response = json.dumps({"headRefOid": SHA, "statusCheckRollup": checks})
    result = run_fake(tmp_path, response)
    assert (result.stdout.strip(), result.returncode) == (expected, code)


def run_fake(tmp_path, response, exit_code=0, delay=0):
    gh = tmp_path / "gh"
    gh.write_text(
        "#!/bin/sh\n"
        + (f"sleep {delay}\n" if delay else "")
        + f"printf '%s' '{response}'\n"
        + f"exit {exit_code}\n"
    )
    gh.chmod(0o755)
    return subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "owner/repo",
            "12",
            SHA,
            "--timeout",
            "1",
            "--interval",
            "0.1",
        ],
        env={**os.environ, "PATH": f"{tmp_path}:{os.environ['PATH']}"},
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.parametrize(
    ("response", "exit_code", "delay"),
    [
        ("", 0, 0),
        ("not-json", 0, 0),
        ("{}", 0, 0),
        (json.dumps({"headRefOid": "b" * 40, "statusCheckRollup": []}), 0, 0),
        (json.dumps({"headRefOid": SHA, "statusCheckRollup": None}), 0, 0),
        ("", 1, 0),
        ("", 0, 3),
    ],
)
def test_api_errors_fail_closed(tmp_path, response, exit_code, delay):
    result = run_fake(tmp_path, response, exit_code, delay)
    assert (result.stdout.strip(), result.returncode) == ("api-error", 4)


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
