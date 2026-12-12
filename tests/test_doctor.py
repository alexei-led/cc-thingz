from __future__ import annotations

import json
from pathlib import Path

import pytest


def write_json(path: Path, data: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data))


def fixture_tree(tmp_path: Path) -> tuple[Path, Path, Path]:
    repo = tmp_path / "repo"
    plugin = tmp_path / "cache/programming/1.0"
    config = tmp_path / "config"
    write_json(
        repo / "src/.agentbundler/packages/programming.json",
        {
            "id": "programming",
            "metadata": {"version": "1.0"},
            "assets": [{"path": "skills/writing-python"}],
        },
    )
    helper = repo / "src/skills/writing-python/scripts/check.py"
    helper.parent.mkdir(parents=True)
    helper.write_text("raise RuntimeError('must never execute')")
    write_json(
        plugin / ".codex-plugin/plugin.json",
        {"name": "programming", "version": "1.0"},
    )
    skill = plugin / "skills/writing-python"
    (skill / "scripts").mkdir(parents=True)
    (skill / "SKILL.md").write_text("# Python")
    (skill / "scripts/check.py").write_text(helper.read_text())
    (config / "agents").mkdir(parents=True)
    for role in ("reviewer", "runner"):
        (config / "agents" / f"{role}.toml").write_text("not read by doctor")
    return repo, plugin, config


def snapshot(root: Path) -> dict:
    return {
        str(path.relative_to(root)): (
            path.read_bytes() if path.is_file() else None,
            path.stat().st_mtime_ns,
        )
        for path in root.rglob("*")
    }


def test_cli_complete_resources_and_read_only(load_script, tmp_path, capsys):
    doctor = load_script("diagnostics/doctor.py")
    repo, plugin, config = fixture_tree(tmp_path)
    before = snapshot(tmp_path)
    assert (
        doctor.main(
            [
                "--repo",
                str(repo),
                "--plugin-root",
                str(plugin.parent.parent),
                "--config-root",
                str(config),
                "--json",
            ]
        )
        == 0
    )
    report = json.loads(capsys.readouterr().out)
    assert snapshot(tmp_path) == before
    assert report["schema_version"] == 1
    assert report["canonical_packages"]["programming"]["skills"] == ["writing-python"]
    assert len(report["plugins"]) == 1
    assert {c["status"] for c in report["checks"]} == {"passed", "unsupported"}
    assert all(c["command"] is None for c in report["checks"])
    assert all(c["timestamp"] and c["cwd"] == str(repo) for c in report["checks"])


def test_missing_helpers_versions_profiles_and_duplicates(load_script, tmp_path):
    doctor = load_script("diagnostics/doctor.py")
    repo, plugin, config = fixture_tree(tmp_path)
    (plugin / "skills/writing-python/scripts/check.py").unlink()
    (config / "agents/reviewer.toml").unlink()
    write_json(
        plugin / ".codex-plugin/plugin.json",
        {
            "name": "programming",
            "version": "0.9",
        },
    )
    old = tmp_path / "cache/py-dev/0.1"
    write_json(old / ".codex-plugin/plugin.json", {"name": "py-dev", "version": "0.1"})
    (old / "skills/writing-python").mkdir(parents=True)
    (old / "skills/writing-python/SKILL.md").write_text("old")
    report = doctor.inspect(repo, [tmp_path / "cache", plugin], config)
    failures = {c["check"] for c in report["checks"] if c["status"] == "failed"}
    assert failures == {
        "obsolete-package",
        "package-version",
        "skill-resources",
        "codex-agent-profile",
        "duplicate-skill",
    }
    assert len(report["plugins"]) == 2


def test_leftover_advisor_profile_is_ignored(load_script, tmp_path):
    doctor = load_script("diagnostics/doctor.py")
    repo, plugin, config = fixture_tree(tmp_path)
    # Advisor no longer ships to Codex; an old install may still have this
    # file on disk. Doctor should neither check it nor flag it.
    (config / "agents/advisor.toml").write_text("leftover from an old install")
    report = doctor.inspect(repo, [tmp_path / "cache", plugin], config)
    profile_checks = [
        c for c in report["checks"] if c["check"] == "codex-agent-profile"
    ]
    assert {Path(c["scope"][0]).name for c in profile_checks} == {
        "reviewer.toml",
        "runner.toml",
    }
    assert all(c["status"] == "passed" for c in profile_checks)


def test_hook_duplicates_do_not_expose_or_execute_commands(load_script, tmp_path):
    doctor = load_script("diagnostics/doctor.py")
    repo, plugin, config = fixture_tree(tmp_path)
    secret = "SECRET_MARKER_NEVER_PRINT"
    group = {"matcher": "Bash", "hooks": [{"type": "command", "command": secret}]}
    write_json(plugin / "hooks/hooks.json", {"hooks": {"PreToolUse": [group, group]}})
    before = snapshot(tmp_path)
    report = doctor.inspect(repo, [plugin], config)
    assert secret not in json.dumps(report)
    assert snapshot(tmp_path) == before
    result = next(c for c in report["checks"] if c["check"] == "hook-registrations")
    assert result["status"] == "failed"
    assert "1 exact duplicate" in result["reason"]


def test_hook_files_missing_from_installed_plugin_fail(load_script, tmp_path):
    doctor = load_script("diagnostics/doctor.py")
    repo, plugin, config = fixture_tree(tmp_path)
    present = plugin / "assets/hooks/present/hook.sh"
    present.parent.mkdir(parents=True)
    present.write_text("exit 0")
    wrapped = (
        "'node' '-e' 'x' '--' '/bin/sh' '-c' ''\"'\"'python3'\"'\"' "
        "\"${PLUGIN_ROOT}\"'\"'\"'/assets/hooks/gone/hook.py'\"'\"''"
    )
    handlers = [
        {
            "type": "command",
            "command": "'bash' \"${PLUGIN_ROOT}\"'/assets/hooks/present/hook.sh'",
        },
        {"type": "command", "command": wrapped},
        {
            "type": "command",
            "command": "bash",
            "args": ["${CLAUDE_PLUGIN_ROOT}/hooks/x.sh"],
        },
    ]
    write_json(plugin / "hooks/hooks.json", {"hooks": {"Stop": [{"hooks": handlers}]}})

    report = doctor.inspect(repo, [plugin], config)

    result = next(c for c in report["checks"] if c["check"] == "hook-files")
    assert result["status"] == "failed"
    assert result["reason"].startswith("2 of 3 referenced hook files missing")
    assert result["scope"] == [
        str(plugin / "assets/hooks/gone/hook.py"),
        str(plugin / "hooks/x.sh"),
    ]


def test_hook_files_present_pass(load_script, tmp_path):
    doctor = load_script("diagnostics/doctor.py")
    repo, plugin, config = fixture_tree(tmp_path)
    script = plugin / "assets/hooks/ok/hook.sh"
    script.parent.mkdir(parents=True)
    script.write_text("exit 0")
    command = 'bash "${PLUGIN_ROOT}/assets/hooks/ok/hook.sh"'
    handler = {"type": "command", "command": command}
    write_json(plugin / "hooks/hooks.json", {"hooks": {"Stop": [{"hooks": [handler]}]}})

    report = doctor.inspect(repo, [plugin], config)

    result = next(c for c in report["checks"] if c["check"] == "hook-files")
    assert result["status"] == "passed"


@pytest.mark.parametrize("content", ["[]", '{"token":"secret"', "null"])
def test_bad_manifest_reports_failure_without_contents(
    load_script,
    tmp_path,
    capsys,
    content,
):
    doctor = load_script("diagnostics/doctor.py")
    repo, plugin, _ = fixture_tree(tmp_path)
    (plugin / ".codex-plugin/plugin.json").write_text(content)
    assert doctor.main(["--repo", str(repo), "--plugin-root", str(plugin)]) == 1
    output = capsys.readouterr().out
    assert "Unreadable or invalid JSON" in output
    assert "secret" not in output


def test_flat_skills_and_absent_roots_are_explicit(load_script, tmp_path):
    doctor = load_script("diagnostics/doctor.py")
    repo, plugin, _ = fixture_tree(tmp_path)
    flat = tmp_path / "skills"
    (flat / "writing-python").mkdir(parents=True)
    (flat / "writing-python/SKILL.md").write_text("local variant")
    report = doctor.inspect(repo, [plugin, tmp_path / "absent"], None, [flat])
    assert any(c["check"] == "duplicate-skill" for c in report["checks"])
    assert any(
        c["check"] == "plugin-root" and c["status"] == "skipped"
        for c in report["checks"]
    )
    assert any(
        c["check"] == "codex-agent-profile" and c["status"] == "skipped"
        for c in report["checks"]
    )


def test_symlinked_skill_is_one_copy(load_script, tmp_path):
    doctor = load_script("diagnostics/doctor.py")
    repo, plugin, _ = fixture_tree(tmp_path)
    shared = tmp_path / "agents-skills"
    (shared / "peer-chat").mkdir(parents=True)
    (shared / "peer-chat/SKILL.md").write_text("shared skill")
    linked = tmp_path / "codex-skills"
    linked.mkdir()
    (linked / "peer-chat").symlink_to(shared / "peer-chat")
    report = doctor.inspect(repo, [plugin], None, [shared, linked])
    assert not any(
        c["check"] == "duplicate-skill" and "peer-chat" in c["reason"]
        for c in report["checks"]
    )


def test_folded_skill_migration_hint(load_script, tmp_path):
    doctor = load_script("diagnostics/doctor.py")
    repo, plugin, _ = fixture_tree(tmp_path)
    flat = tmp_path / "skills"
    (flat / "reviewing-instructions").mkdir(parents=True)
    (flat / "reviewing-instructions/SKILL.md").write_text("old")
    report = doctor.inspect(repo, [plugin], None, [flat])
    result = next(c for c in report["checks"] if c["check"] == "obsolete-skill")
    assert result["status"] == "failed"
    assert (
        result["reason"] == "reviewing-instructions: review migration to writing-skills"
    )
    clean = doctor.inspect(repo, [plugin], None)
    assert not any(c["check"] == "obsolete-skill" for c in clean["checks"])


def test_target_restrictions_do_not_report_intentional_gaps(load_script, tmp_path):
    doctor = load_script("diagnostics/doctor.py")
    repo, plugin, _ = fixture_tree(tmp_path)
    manifest = repo / "src/.agentbundler/packages/programming.json"
    data = json.loads(manifest.read_text())
    data["assets"].append({"path": "skills/claude-only", "targets": ["claude"]})
    write_json(manifest, data)
    report = doctor.inspect(repo, [plugin], None)
    assert not any(c["status"] == "failed" for c in report["checks"])
    assert "claude-only" in report["canonical_packages"]["programming"]["skills"]


def test_explicit_skill_root_never_scans_home(
    load_script, tmp_path, monkeypatch, capsys
):
    doctor = load_script("diagnostics/doctor.py")
    repo, _, _ = fixture_tree(tmp_path)
    monkeypatch.setattr(Path, "home", lambda: pytest.fail("Unexpected home scan"))
    assert (
        doctor.main(["--repo", str(repo), "--skill-root", str(tmp_path), "--json"]) == 0
    )
    assert json.loads(capsys.readouterr().out)["plugins"] == []


@pytest.mark.parametrize(
    ("old_name", "replacement"),
    [
        ("dev-workflow", "dev-flow"),
        ("python-dev", "programming"),
        ("rust-dev", "programming"),
    ],
)
def test_historical_package_migrations(load_script, tmp_path, old_name, replacement):
    doctor = load_script("diagnostics/doctor.py")
    repo, plugin, _ = fixture_tree(tmp_path)
    write_json(
        plugin / ".codex-plugin/plugin.json",
        {
            "name": old_name,
            "version": "0.1",
        },
    )
    report = doctor.inspect(repo, [plugin], None)
    result = next(c for c in report["checks"] if c["check"] == "obsolete-package")
    assert result["status"] == "failed"
    assert result["reason"] == f"{old_name}: review migration to {replacement}"


def test_bundled_catalog_matches_source_contract(load_script):
    doctor = load_script("diagnostics/doctor.py")
    repo = Path(__file__).resolve().parents[1]
    expected = doctor.Inspection(repo).canonical()
    for package in expected.values():
        package.pop("version")
        package.pop("source")
    bundled = json.loads(
        (repo / "src/skills/installation-doctor/assets/catalog.json").read_text()
    )
    assert bundled == expected


@pytest.mark.parametrize(
    "manifest",
    [
        ".codex-plugin/plugin.json",
        ".claude-plugin/plugin.json",
        ".cursor-plugin/plugin.json",
        "plugin.json",
        "package.json",
    ],
)
def test_installed_doctor_runs_without_checkout(tmp_path, manifest):
    import shutil
    import subprocess
    import sys

    repo = Path(__file__).resolve().parents[1]
    installation = tmp_path / "installed"
    skill = installation / "skills/installation-doctor"
    shutil.copytree(repo / "src/skills/installation-doctor", skill)
    write_json(
        installation / manifest,
        {
            "name": "cc-thingz" if manifest == "package.json" else "discovery",
            "version": "91.2.3",
        },
    )
    plugin = tmp_path / "scan/programming"
    write_json(
        plugin / ".codex-plugin/plugin.json",
        {"name": "programming", "version": "91.2.3"},
    )
    workspace = tmp_path / "empty-workspace"
    workspace.mkdir()
    before = snapshot(tmp_path)
    command = [sys.executable, "-I", "-B", str(skill / "scripts/doctor.py")]
    help_result = subprocess.run(
        [*command, "--help"], cwd=workspace, capture_output=True, text=True
    )
    assert help_result.returncode == 0
    assert "--repo" in help_result.stdout
    result = subprocess.run(
        [*command, "--plugin-root", str(plugin), "--json"],
        cwd=workspace,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 1
    assert result.stderr == ""
    report = json.loads(result.stdout)
    assert "No source package manifests" not in result.stdout
    assert all(
        package["version"] == "91.2.3"
        for package in report["canonical_packages"].values()
    )
    assert any(
        check["check"] == "package-version" and check["status"] == "passed"
        for check in report["checks"]
    )
    resources = [
        check for check in report["checks"] if check["check"] == "skill-resources"
    ]
    assert resources and all(check["status"] == "failed" for check in resources)
    assert any("SKILL.md" in path for check in resources for path in check["scope"])
    assert str(repo) not in result.stdout
    assert snapshot(tmp_path) == before


def test_standalone_skill_without_manifest_skips_version(tmp_path):
    import shutil
    import subprocess
    import sys

    source = Path(__file__).resolve().parents[1] / "src/skills/installation-doctor"
    skill = tmp_path / "installation-doctor"
    shutil.copytree(source, skill)
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            "-B",
            str(skill / "scripts/doctor.py"),
            "--skill-root",
            str(tmp_path),
            "--json",
        ],
        cwd=tmp_path,
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0
    report = json.loads(result.stdout)
    assert any(
        check["check"] == "catalog-version" and check["status"] == "skipped"
        for check in report["checks"]
    )
    assert report["canonical_packages"]["discovery"]["version"] is None
