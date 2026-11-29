import os
import subprocess
from pathlib import Path

from conftest import REPO_ROOT


def run_eval(
    tmp_path: Path, target: str, judge: str = "", extra: dict[str, str] | None = None
) -> subprocess.CompletedProcess[str]:
    cli = tmp_path / "eval"
    cli.write_text('#!/bin/sh\nprintf "%s\\n" "$@" > "$CAPTURE"\n', encoding="utf-8")
    cli.chmod(0o755)
    env = {
        **os.environ,
        "OPENAI_API_KEY": "unused",
        "SKILL_EVAL_TARGET": target,
        "SKILL_EVAL_JUDGE": judge,
        "CAPTURE": str(tmp_path / "args"),
        **(extra or {}),
    }
    return subprocess.run(
        [
            "make",
            "skill-evals",
            f"SKILL_EVAL_ROOT={tmp_path / 'root'}",
            f"SKILL_EVAL_WORKSPACE={tmp_path / 'workspace'}",
            f"SKILL_EVAL_CLI={cli}",
        ],
        cwd=REPO_ROOT,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


def test_skill_eval_requires_an_explicit_target(tmp_path: Path) -> None:
    result = run_eval(tmp_path, "")

    assert result.returncode != 0
    assert "SKILL_EVAL_TARGET missing" in result.stderr
    assert not (tmp_path / "args").exists()


def test_skill_eval_defaults_judge_to_target(tmp_path: Path) -> None:
    result = run_eval(tmp_path, "model with spaces")

    assert result.returncode == 0, result.stderr
    args = (tmp_path / "args").read_text(encoding="utf-8").splitlines()
    assert args[args.index("--target") + 1] == "model with spaces"
    assert args[args.index("--judge") + 1] == "model with spaces"


def test_skill_eval_accepts_a_separate_judge(tmp_path: Path) -> None:
    result = run_eval(tmp_path, "target", "judge")

    assert result.returncode == 0, result.stderr
    args = (tmp_path / "args").read_text(encoding="utf-8").splitlines()
    assert args[args.index("--target") + 1] == "target"
    assert args[args.index("--judge") + 1] == "judge"


def test_skill_eval_accepts_an_openai_compatible_endpoint(tmp_path: Path) -> None:
    result = run_eval(
        tmp_path,
        "target",
        extra={
            "SKILL_EVAL_BASE_URL": "https://example.invalid/v1",
            "SKILL_EVAL_API_KEY_ENV": "CUSTOM_EVAL_KEY",
            "CUSTOM_EVAL_KEY": "unused",
        },
    )

    assert result.returncode == 0, result.stderr
    args = (tmp_path / "args").read_text(encoding="utf-8").splitlines()
    assert args[args.index("--base-url") + 1] == "https://example.invalid/v1"
    assert args[args.index("--api-key-env") + 1] == "CUSTOM_EVAL_KEY"


def test_skill_eval_rejects_an_empty_provider_key(tmp_path: Path) -> None:
    result = run_eval(
        tmp_path,
        "target",
        extra={"SKILL_EVAL_API_KEY_ENV": "CUSTOM_EVAL_KEY", "CUSTOM_EVAL_KEY": ""},
    )

    assert result.returncode != 0
    assert "CUSTOM_EVAL_KEY missing" in result.stderr
    assert not (tmp_path / "args").exists()


def test_plugin_eval_requires_an_explicit_judge() -> None:
    result = subprocess.run(
        [
            "make",
            "-o",
            "plugin-evals-prepare",
            "plugin-evals",
            "PLUGIN_EVAL_PACKAGE=git-flow",
            "PLUGIN_EVAL_JUDGE=",
        ],
        cwd=REPO_ROOT,
        env={**os.environ, "PATH": "/usr/bin:/bin"},
        capture_output=True,
        text=True,
        check=False,
    )

    assert result.returncode != 0
    assert "set PLUGIN_EVAL_JUDGE=<model>" in result.stderr
