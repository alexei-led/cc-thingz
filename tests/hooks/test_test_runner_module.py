"""Unit tests for the Python test-runner hook that the Bats suite cannot reach.

The Bats suite (test_test_runner.bats) covers the hook through its process
interface. These tests cover pure helpers, the process-group runner, and the
failure paths that need a monkeypatched system boundary.
"""

from __future__ import annotations

import ast
import importlib.util
import json
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

import pytest
from conftest import REPO_ROOT

HOOK_PATH = REPO_ROOT / "src/hooks/test-runner/hook.py"
spec = importlib.util.spec_from_file_location("test_runner_hook", HOOK_PATH)
assert spec and spec.loader
hook = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hook)


def run_hook(
    payload: str, tmp_path: Path, **env: str
) -> subprocess.CompletedProcess[str]:
    clean = {
        key: value
        for key, value in os.environ.items()
        if not key.startswith(("SKIP_TESTS", "TEST_RUNNER", "HOOK_"))
    }
    return subprocess.run(
        [sys.executable, str(HOOK_PATH)],
        input=payload,
        capture_output=True,
        text=True,
        cwd=tmp_path,
        env={**clean, **env},
        timeout=30,
        check=False,
    )


def test_source_parses_as_python_39() -> None:
    # Hooks run on the user's python3; macOS ships 3.9.
    ast.parse(HOOK_PATH.read_text(), feature_version=(3, 9))


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        (None, 90),
        ("", 90),
        ("abc", 90),
        ("1.5", 90),
        ("-3", 90),
        ("0", 1),
        ("500", 110),
        ("008", 8),
        ("010", 10),
    ],
)
def test_timeout_normalization(value: str | None, expected: int) -> None:
    assert hook.normalize_timeout(value) == expected


def test_metadata_plain_pi_and_vendor_fallback(tmp_path: Path) -> None:
    cwd = str(tmp_path)
    plain = json.dumps({"cwd": cwd, "session_id": "s1"})
    assert hook.parse_metadata(plain) == (False, cwd, "s1")
    pi = json.dumps({"event": "stop", "piEvent": {"cwd": cwd, "session_id": "s2"}})
    assert hook.parse_metadata(pi) == (True, cwd, "s2")
    vendor = json.dumps(
        {"event": "stop", "piEvent": {}, "vendorEvent": {"cwd": cwd, "session_id": 7}}
    )
    assert hook.parse_metadata(vendor) == (True, cwd, "7")
    assert hook.parse_metadata("") == (False, "", "default")
    assert hook.parse_metadata('{"session_id":""}') == (False, "", "default")


@pytest.mark.parametrize(
    "raw",
    [
        "{",
        "[]",
        '{"cwd": 5}',
        '{"cwd": "/definitely/not/a/dir"}',
        '{"cwd": "a\\u0000b"}',
        '{"event": "stop", "piEvent": "x"}',
    ],
)
def test_metadata_rejects_invalid_input(raw: str) -> None:
    with pytest.raises(ValueError):
        hook.parse_metadata(raw)


def test_session_ids_are_path_safe() -> None:
    assert hook.safe_session_id("../a b") == ".._a_b"
    assert hook.safe_session_id("é") == "__"
    assert hook.safe_session_id("") == "default"


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("pkg/foo.py", True),
        ("src/Service.kt", True),
        ("Cargo.toml", True),
        # Manifest names count as code only at the hook root, as before.
        ("crates/app/Cargo.toml", False),
        ("README.md", False),
    ],
)
def test_code_extension_filter(path: str, expected: bool) -> None:
    assert hook.has_code_extension(path) is expected


def test_excluded_paths_match_substrings() -> None:
    assert hook.path_is_excluded("a/node_modules/x.js")
    assert hook.path_is_excluded("build/x.py")
    assert not hook.path_is_excluded("src/x.py")


def test_compact_output_drops_blanks_and_caps_lines_and_bytes() -> None:
    assert hook.compact_output("a\n\n  \nb\n") == "a\nb"
    many = "\n".join(f"line {n}" for n in range(500))
    lines = hook.compact_output(many).splitlines()
    assert len(lines) == hook.COMPACT_LINES + 1
    assert lines[-1] == "... output truncated ..."
    long = hook.compact_output("x" * 50_000).splitlines()
    assert len(long[0]) == hook.COMPACT_BYTES
    assert long[-1] == "... output truncated ..."


def test_scoped_env_restores_previous_value(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("TR_SCOPE", "outer")
    with hook.scoped_env("TR_SCOPE", "inner"):
        assert os.environ["TR_SCOPE"] == "inner"
    assert os.environ["TR_SCOPE"] == "outer"
    with hook.scoped_env("TR_SCOPE_NEW", "1"):
        pass
    assert "TR_SCOPE_NEW" not in os.environ


def test_chdir_keeps_pwd_logical_through_a_symlink(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = tmp_path / "real"
    (real / "api").mkdir(parents=True)
    link = tmp_path / "link"
    link.symlink_to(real)
    monkeypatch.chdir(link)
    monkeypatch.setenv("PWD", str(link))

    hook.chdir("api")
    child = subprocess.run(
        ["sh", "-c", 'printf %s "$PWD"'], capture_output=True, text=True, check=True
    )
    assert child.stdout == f"{link}/api"
    hook.chdir(hook.logical_cwd() + "/..")
    assert os.environ["PWD"] == str(link)


def test_relative_paths_stay_inside_the_hook_root(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    root = os.path.realpath(tmp_path)
    (tmp_path / "pkg").mkdir()
    (tmp_path / "pkg/a.py").touch()
    outside = tmp_path.parent / "outside.py"
    assert hook.hook_relative_file(root, "pkg/a.py") == "pkg/a.py"
    assert hook.hook_relative_file(root, f"{root}/pkg/a.py") == "pkg/a.py"
    assert hook.hook_relative_file(root, "pkg/../pkg/a.py") == "pkg/a.py"
    assert hook.hook_relative_file(root, str(outside)) is None
    assert hook.hook_relative_file(root, "../outside.py") is None
    assert hook.hook_relative_file(root, "missing/a.py") is None


def test_uv_pytest_args_prefers_project_then_extra_then_group(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text('[project]\nname = "x"\ndependencies = ["pytest>=8"]\n')
    assert hook.uv_pytest_args() == ["run"]
    pyproject.write_text(
        '[project]\nname = "x"\n[project.optional-dependencies]\ndev = ["pytest-cov"]\n'
    )
    assert hook.uv_pytest_args() == ["run", "--extra", "dev"]
    pyproject.write_text('[dependency-groups]\nci = ["pytest"]\nlint = ["ruff"]\n')
    assert hook.uv_pytest_args() == ["run", "--group", "ci"]
    pyproject.write_text('[project]\nname = "x"\n')
    assert hook.uv_pytest_args() is None
    pyproject.write_text("project = 5\n")
    assert hook.uv_pytest_args() is None


def test_light_toml_reader_matches_tomllib_for_dependency_tables() -> None:
    import tomllib

    text = (
        '[project]\nname = "x"\ndependencies = [\n  "a", # c\n  "pytest",\n]\n'
        '[project.optional-dependencies]\ntest = ["pytest"]\n'
        '[dependency-groups]\ndev = ["pytest", {include-group = "test"}]\n'
    )
    light, real = hook.parse_light_toml(text), tomllib.loads(text)
    assert light["project"]["dependencies"] == real["project"]["dependencies"]
    assert (
        light["project"]["optional-dependencies"]
        == real["project"]["optional-dependencies"]
    )
    assert hook.contains_pytest(light["dependency-groups"])


def test_package_json_script_detection(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.chdir(tmp_path)
    assert not hook.package_json_has_script("test")
    package = tmp_path / "package.json"
    package.write_text('{"scripts": {"test": "x", "bad": 1}}')
    assert hook.package_json_has_script("test")
    assert not hook.package_json_has_script("bad")
    package.write_text("[1]")
    assert not hook.package_json_has_script("test")
    package.write_text('{"scripts":')
    assert not hook.package_json_has_script("test")


def test_runner_times_out_and_kills_the_whole_process_group(tmp_path: Path) -> None:
    marker = tmp_path / "survived"
    child = tmp_path / "child.py"
    child.write_text(
        f"import time, pathlib\ntime.sleep(3)\npathlib.Path({str(marker)!r}).touch()\n"
    )
    parent = tmp_path / "parent.py"
    parent.write_text(
        "import subprocess, sys, time\n"
        f"subprocess.Popen([sys.executable, {str(child)!r}])\n"
        "time.sleep(30)\n"
    )
    start = time.monotonic()
    code, _ = hook.Hook().run_with_deadline(0.5, [sys.executable, str(parent)])
    assert code == 124
    assert time.monotonic() - start < 5
    time.sleep(3.5)
    assert not marker.exists()


def test_runner_reports_exit_codes_signals_and_missing_commands() -> None:
    runner = hook.Hook()
    assert runner.run_with_deadline(5, [sys.executable, "-c", "print('hi')"]) == (
        0,
        "hi\n",
    )
    code, output = runner.run_with_deadline(
        5,
        [
            sys.executable,
            "-c",
            "import sys; print('bad', file=sys.stderr); sys.exit(7)",
        ],
    )
    assert (code, output) == (7, "bad\n")
    kill = "import os, signal; os.kill(os.getpid(), signal.SIGTERM)"
    assert runner.run_with_deadline(5, [sys.executable, "-c", kill])[0] == 128 + 15
    assert runner.run_with_deadline(5, ["/no/such/tool"])[0] == 127


def test_runner_caps_output_and_stops_the_producer() -> None:
    flood = "import sys\nwhile True:\n    sys.stdout.write('x' * 65536)\n"
    start = time.monotonic()
    code, output = hook.Hook().run_with_deadline(30, [sys.executable, "-c", flood])
    assert code == 125
    assert "exceeded" in output
    assert len(output) <= hook.OUTPUT_LIMIT_BYTES + 100
    assert time.monotonic() - start < 15


def test_report_file_creation_failure_is_advisory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(*_args, **_kwargs):
        raise OSError("no space")

    monkeypatch.setattr(hook.tempfile, "mkstemp", fail)
    runner = hook.Hook()
    assert runner.run_js_reported_tests("JS", "vitest", ["/no/such/vitest"]) == 0
    assert runner.incomplete
    assert not runner.tests_ran


def test_internal_errors_are_advisory(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    def explode(self):
        raise RuntimeError("boom")

    monkeypatch.setattr(hook.Hook, "run", explode)
    monkeypatch.setattr(hook.signal, "signal", lambda *_args: None)
    with pytest.raises(SystemExit) as exit_info:
        hook.main()
    assert exit_info.value.code == 0
    assert "Test hook internal error (RuntimeError: boom)" in capsys.readouterr().err


def test_stdin_input_is_used_and_disabled_by_default(tmp_path: Path) -> None:
    payload = json.dumps({"cwd": str(tmp_path), "session_id": "stdin"})
    result = run_hook(payload, tmp_path)
    assert result.returncode == 0
    assert "Tests skipped" in result.stderr
    assert result.stdout == ""


def test_pi_stop_envelope_always_answers_allow_on_stdout(tmp_path: Path) -> None:
    envelope = {"event": "stop", "piEvent": {"cwd": str(tmp_path)}}
    skipped = run_hook(json.dumps(envelope), tmp_path)
    assert skipped.returncode == 0
    assert skipped.stdout == '{"decision":"allow"}\n'
    invalid = run_hook('{"event":"stop","piEvent":"x"}', tmp_path, SKIP_TESTS="0")
    assert invalid.returncode == 0
    assert "metadata" in invalid.stderr
    assert invalid.stdout == ""


def test_hook_input_env_is_not_inherited_by_test_commands(tmp_path: Path) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (tmp_path / "one.go").touch()
    (tmp_path / "go.mod").touch()
    tool = bin_dir / "go"
    tool.write_text('#!/bin/sh\nprintf "%s" "${HOOK_INPUT_JSON-unset}" >go.env\n')
    tool.chmod(0o755)
    state = tmp_path / ".git/cc-thingz/hooks-v2/hook-files-env"
    state.parent.mkdir(parents=True)
    state.write_text("one.go\n")
    payload = json.dumps({"cwd": str(tmp_path), "session_id": "env"})
    result = run_hook(
        "",
        tmp_path,
        SKIP_TESTS="0",
        HOOK_INPUT_JSON=payload,
        PATH=f"{bin_dir}:{os.environ['PATH']}",
    )
    assert result.returncode == 0, result.stderr
    assert (tmp_path / "go.env").read_text() == "unset"


def test_cancellation_signal_leaves_pending_state_and_exits_zero(
    tmp_path: Path,
) -> None:
    subprocess.run(["git", "init", "-q", str(tmp_path)], check=True)
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    (tmp_path / "one.go").touch()
    tool = bin_dir / "go"
    tool.write_text("#!/bin/sh\ntouch started\nsleep 30\n")
    tool.chmod(0o755)
    state = tmp_path / ".git/cc-thingz/hooks-v2/hook-files-sig"
    state.parent.mkdir(parents=True)
    state.write_text("one.go\n")
    env = {
        **os.environ,
        "SKIP_TESTS": "0",
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
    }
    payload = tmp_path / "payload.json"
    payload.write_text(json.dumps({"cwd": str(tmp_path), "session_id": "sig"}))
    with payload.open() as stdin:
        proc = subprocess.Popen(
            [sys.executable, str(HOOK_PATH)],
            cwd=tmp_path,
            env=env,
            stdin=stdin,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
        )
    deadline = time.monotonic() + 15
    while not (tmp_path / "started").exists() and time.monotonic() < deadline:
        time.sleep(0.02)
    proc.send_signal(signal.SIGTERM)
    proc.communicate(timeout=10)
    assert proc.returncode == 0
    assert state.read_text() == "one.go\n"
