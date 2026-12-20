"""Distribution and release contracts for Agent Bundler output."""

from __future__ import annotations

import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tomllib
from pathlib import Path

import frontmatter
import pytest
import yaml
from conftest import REPO_ROOT, _load

notes = _load(str(REPO_ROOT / "src/skills/releasing-code/scripts/release_notes.py"))
PACKAGE_IDS = {
    "browser",
    "dev-flow",
    "discovery",
    "git-flow",
    "infra-ops",
    "programming",
}
INSTALL_ROOTS = {
    "claude": ".claude-plugin/marketplace.json",
    "codex": ".agents/plugins/marketplace.json",
    "cursor": ".cursor-plugin/marketplace.json",
    "grok": ".claude-plugin/marketplace.json",
    "pi": "package.json",
}
PI_NATIVE_ASSET_ROOT = REPO_ROOT / "src/plugins/pi/extensions"


def _pi_native_asset_files() -> set[str]:
    return {
        str(path.relative_to(PI_NATIVE_ASSET_ROOT))
        for path in PI_NATIVE_ASSET_ROOT.rglob("*")
        if path.is_file()
        and ".agentbundler" not in path.parts
        and "__pycache__" not in path.parts
        and path.suffix != ".pyc"
    }


EXPECTED_AGENTS = {
    "claude": {"engineer", "reviewer", "runner"},
    "codex": {"reviewer", "runner"},
    "pi": {"advisor", "engineer", "reviewer", "runner"},
    "cursor": {"reviewer", "runner"},
    "grok": {"engineer", "reviewer", "runner"},
}


def _run_package(output: Path) -> None:
    subprocess.run(
        ["agbun", "package", "--root", str(REPO_ROOT), "--out", str(output)],
        check=True,
    )


@pytest.fixture(scope="module")
def release_artifacts(tmp_path_factory: pytest.TempPathFactory) -> Path:
    output = tmp_path_factory.mktemp("release-artifacts")
    _run_package(output)
    return output


def _metadata(path: str) -> dict[str, object]:
    return frontmatter.loads((REPO_ROOT / path).read_text()).metadata


def _codex_agent(name: str) -> dict[str, object]:
    return tomllib.loads(
        (REPO_ROOT / "dist/codex/.codex/agents" / f"{name}.toml").read_text()
    )


def test_release_archives_have_native_install_roots(release_artifacts: Path) -> None:
    archives = {path.name: path for path in release_artifacts.iterdir()}
    assert set(archives) == set(notes.bundle_assets(REPO_ROOT / "agentbundle.json"))
    source_skills = {
        path.parent.name for path in (REPO_ROOT / "src/skills").glob("*/SKILL.md")
    }

    for target, root in INSTALL_ROOTS.items():
        suffix = "tgz" if target == "pi" else "tar.gz"
        path = archives[f"alexei-led-cc-thingz-{target}.{suffix}"]
        with tarfile.open(path) as archive:
            members = set(archive.getnames())
        assert root in members
        assert all(not name.startswith(("/", "../")) for name in members)
        assert all("/__pycache__/" not in f"/{name}" for name in members)
        assert all(not name.endswith(".pyc") for name in members)
        assert any(
            name.endswith("skills/releasing-code/scripts/release_notes.py")
            for name in members
        )
        assert {
            Path(name).parent.name for name in members if name.endswith("/SKILL.md")
        } == source_skills
        agent_dir = {"pi": "agents", "codex": ".codex/agents"}.get(
            target, "dev-flow/agents"
        )
        ext = "toml" if target == "codex" else "md"
        assert {
            name
            for name in members
            if name.startswith(f"{agent_dir}/") and name.endswith(f".{ext}")
        } == {f"{agent_dir}/{role}.{ext}" for role in EXPECTED_AGENTS[target]}
        if target == "pi":
            assert "extensions/agentbundler-hooks.ts" in members
            assert _pi_native_asset_files() <= members
        else:
            assert PACKAGE_IDS <= {name.split("/", 1)[0] for name in members}


def test_release_archives_are_deterministic(
    release_artifacts: Path, tmp_path: Path
) -> None:
    second = tmp_path / "second"
    _run_package(second)

    first_hashes = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in release_artifacts.iterdir()
    }
    second_hashes = {
        path.name: hashlib.sha256(path.read_bytes()).hexdigest()
        for path in second.iterdir()
    }
    assert first_hashes == second_hashes


# The Claude hook test below already registers the archive.
@pytest.mark.parametrize("target", ["codex", "grok"])
def test_release_marketplace_registers_in_isolated_home(
    release_artifacts: Path,
    tmp_path: Path,
    target: str,
) -> None:
    executable = shutil.which(target)
    if executable is None:
        pytest.skip(f"{target} CLI is not installed")

    archive_path = release_artifacts / f"alexei-led-cc-thingz-{target}.tar.gz"
    package_root = tmp_path / "package"
    package_root.mkdir()
    with tarfile.open(archive_path, "r:gz") as archive:
        archive.extractall(package_root, filter="data")

    environment = os.environ.copy()
    environment.update(
        {
            "HOME": str(tmp_path / "home"),
            "CLAUDE_CONFIG_DIR": str(tmp_path / "claude"),
            "CODEX_HOME": str(tmp_path / "codex"),
            "XDG_CACHE_HOME": str(tmp_path / "cache"),
            "XDG_CONFIG_HOME": str(tmp_path / "config"),
        }
    )
    for key in (
        "HOME",
        "CLAUDE_CONFIG_DIR",
        "CODEX_HOME",
        "XDG_CACHE_HOME",
        "XDG_CONFIG_HOME",
    ):
        Path(environment[key]).mkdir(parents=True, exist_ok=True)

    arguments = [executable, "plugin", "marketplace", "add", str(package_root)]
    if target == "codex":
        arguments.append("--json")
    subprocess.run(arguments, env=environment, check=True)


def test_claude_release_hooks_load_once(
    release_artifacts: Path, tmp_path: Path
) -> None:
    claude = shutil.which("claude")
    if claude is None:
        pytest.skip("Claude CLI is not installed")

    package_root = tmp_path / "package"
    package_root.mkdir()
    with tarfile.open(
        release_artifacts / "alexei-led-cc-thingz-claude.tar.gz", "r:gz"
    ) as archive:
        archive.extractall(package_root, filter="data")

    for package_id in ("dev-flow", "git-flow"):
        manifest = json.loads(
            (package_root / package_id / ".claude-plugin/plugin.json").read_text()
        )
        assert "hooks" not in manifest
        assert (package_root / package_id / "hooks/hooks.json").is_file()

    environment = os.environ.copy()
    environment.update(
        {
            "HOME": str(tmp_path / "home"),
            "CLAUDE_CONFIG_DIR": str(tmp_path / "claude"),
            "XDG_CACHE_HOME": str(tmp_path / "cache"),
            "XDG_CONFIG_HOME": str(tmp_path / "config"),
        }
    )
    for key in (
        "HOME",
        "CLAUDE_CONFIG_DIR",
        "XDG_CACHE_HOME",
        "XDG_CONFIG_HOME",
    ):
        Path(environment[key]).mkdir(parents=True, exist_ok=True)

    project = tmp_path / "project"
    project.mkdir()
    subprocess.run(
        [claude, "plugin", "marketplace", "add", str(package_root)],
        cwd=project,
        env=environment,
        check=True,
    )
    for package_id in ("dev-flow", "git-flow"):
        subprocess.run(
            [
                claude,
                "plugin",
                "install",
                f"{package_id}@alexei-led-cc-thingz",
                "--scope",
                "user",
            ],
            cwd=project,
            env=environment,
            check=True,
        )

    plugins = json.loads(
        subprocess.run(
            [claude, "plugin", "list", "--json"],
            cwd=project,
            env=environment,
            capture_output=True,
            check=True,
            text=True,
        ).stdout
    )
    by_id = {plugin["id"].split("@", 1)[0]: plugin for plugin in plugins}
    for package_id in ("dev-flow", "git-flow"):
        assert by_id[package_id].get("errors", []) == []


def test_pi_release_archive_installs_in_isolated_project(
    release_artifacts: Path, tmp_path: Path
) -> None:
    pi = shutil.which("pi")
    if pi is None:
        pytest.skip("Pi CLI is not installed")
    assert pi is not None

    project = tmp_path / "project"
    project.mkdir()
    environment = os.environ.copy()
    environment.update(
        {
            "HOME": str(tmp_path / "home"),
            "PI_CODING_AGENT_DIR": str(tmp_path / "agent"),
            "XDG_CACHE_HOME": str(tmp_path / "cache"),
            "XDG_CONFIG_HOME": str(tmp_path / "config"),
            "PI_OFFLINE": "1",
        }
    )
    archive = release_artifacts / "alexei-led-cc-thingz-pi.tgz"
    extracted = tmp_path / "release"
    extracted.mkdir()
    with tarfile.open(archive) as package:
        package.extractall(extracted, filter="data")
    npm = shutil.which("npm")
    if npm is None:
        pytest.skip("npm is needed to prepare archive runtime dependencies")
    subprocess.run(
        [npm, "install", "--omit=dev", "--ignore-scripts", "--no-audit", "--no-fund"],
        cwd=extracted,
        env=environment,
        check=True,
        timeout=90,
    )
    subprocess.run(
        [pi, "install", str(extracted), "-l", "--approve"],
        cwd=project,
        env=environment,
        check=True,
        timeout=30,
    )

    settings = json.loads((project / ".pi/settings.json").read_text())
    assert extracted.resolve() in {
        (project / ".pi" / package).resolve() for package in settings["packages"]
    }
    rpc = subprocess.run(
        [pi, "--mode", "rpc", "--no-session", "--approve"],
        cwd=project,
        env=environment,
        input='{"id":"archive-probe","type":"get_commands"}\n',
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert rpc.returncode == 0, rpc.stderr
    response = next(
        json.loads(line)
        for line in rpc.stdout.splitlines()
        if json.loads(line).get("id") == "archive-probe"
    )
    assert response["success"]
    assert {"permissions", "plan"} <= {
        command["name"] for command in response["data"]["commands"]
    }


def test_generated_agent_frontmatter_preserves_target_envelopes() -> None:
    reviewer_tools = _metadata("dist/claude/dev-flow/agents/reviewer.md")["tools"]
    assert isinstance(reviewer_tools, list)
    assert set(reviewer_tools) == {"Read", "Grep", "Glob", "LS"}
    assert _metadata("dist/claude/dev-flow/agents/runner.md")["tools"] == [
        "Read",
        "Grep",
        "Glob",
        "LS",
        "Bash(git status*)",
        "Bash(git log*)",
        "Bash(git show*)",
        "Bash(git diff*)",
        "Bash(ls*)",
        "Bash(wc*)",
        "Bash(head*)",
        "Bash(tail*)",
        "Bash(du*)",
        "Bash(df*)",
        "Bash(ps*)",
    ]
    engineer_tools = _metadata("dist/claude/dev-flow/agents/engineer.md")["tools"]
    assert isinstance(engineer_tools, list)
    assert engineer_tools[:7] == [
        "Read",
        "Edit",
        "Write",
        "Bash",
        "Grep",
        "Glob",
        "LS",
    ]

    pi_expected = {
        "advisor": ("read, grep, find, ls, bash", False),
        "engineer": ("read, edit, write, bash, grep, find, ls", None),
        "reviewer": ("read, grep, find, ls, contact_supervisor", None),
        "runner": ("read, grep, find, ls, bash", False),
    }
    for role, (tools, completion_guard) in pi_expected.items():
        metadata = _metadata(f"dist/pi/agents/{role}.md")
        assert metadata["package"] == "cc-thingz"
        assert metadata["tools"] == tools
        assert metadata.get("completionGuard") is completion_guard

    reviewer_metadata = _metadata("dist/pi/agents/reviewer.md")
    assert reviewer_metadata["inheritProjectContext"] is True

    for role in ("reviewer", "runner"):
        profile = _codex_agent(role)
        assert profile["name"] == role
        assert profile["sandbox_mode"] == "read-only"
        assert profile["developer_instructions"]


def test_source_and_generated_versions_are_consistent() -> None:
    version = notes.validate_release_version_contract(
        notes.collect_release_versions(REPO_ROOT)
    )
    dist = REPO_ROOT / "dist"
    assert json.loads((dist / "pi/package.json").read_text())["version"] == version
    for target, root in INSTALL_ROOTS.items():
        if target == "pi":
            continue
        catalog = json.loads((dist / target / root).read_text())
        if target != "codex":
            header = catalog["metadata"] if target == "cursor" else catalog
            assert header["version"] == version
            for plugin in catalog["plugins"]:
                assert plugin["version"] == version, plugin["name"]
        marker = "claude" if target == "grok" else target
        for path in (dist / target).glob(f"*/.{marker}-plugin/plugin.json"):
            assert json.loads(path.read_text())["version"] == version, path


@pytest.mark.parametrize(
    "workflow",
    sorted((REPO_ROOT / ".github/workflows").glob("*.yml")),
    ids=lambda path: path.name,
)
def test_external_actions_are_commit_pinned(workflow: Path) -> None:
    actions = re.findall(r"uses: (\S+)", workflow.read_text())
    assert actions
    for action in actions:
        if not action.startswith("./"):
            assert re.fullmatch(r"[^@]+@[0-9a-f]{40}", action), action


def test_make_check_does_not_rebuild_generated_files() -> None:
    dry_run = subprocess.run(
        ["make", "--no-print-directory", "-n", "check"],
        cwd=REPO_ROOT,
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    assert "agbun check --root ." in dry_run
    assert "agbun build" not in dry_run

    generated_dry_run = subprocess.run(
        ["make", "--no-print-directory", "-n", "check-generated"],
        cwd=REPO_ROOT,
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    assert "agbun build --root ." in generated_dry_run
    assert "git diff --exit-code -- dist" in generated_dry_run
    assert "agbun check --root ." in generated_dry_run
    assert (
        generated_dry_run.index("agbun build --root .")
        < generated_dry_run.index("git diff --exit-code -- dist")
        < generated_dry_run.index("agbun check --root .")
    )
    pre_push = (REPO_ROOT / "scripts/git-hooks/pre-push").read_text()
    assert "make check-generated || {" in pre_push
    assert "make check || {" not in pre_push
    assert pre_push.index("make check-generated") < pre_push.index("make test-fast")


def test_release_workflow_repair_uses_selected_source_and_preserves_prior_notes() -> (
    None
):
    workflow = (REPO_ROOT / ".github/workflows/release.yml").read_text()
    jobs = yaml.safe_load(workflow)["jobs"]
    for job in jobs.values():
        for step in job.get("steps", []):
            if step.get("uses", "").startswith("actions/checkout@"):
                assert step["with"]["persist-credentials"] is False
    assert "gh release create" not in workflow
    assert "gh release edit" not in workflow
    (publish,) = [
        step
        for step in jobs["release"]["steps"]
        if step.get("uses", "").startswith("softprops/action-gh-release@")
    ]
    assert publish["with"]["overwrite_files"] is False
    assert publish["with"]["generate_release_notes"] is False
    assert "github.ref_name == github.event.repository.default_branch" in workflow
    assert "ref: ${{ inputs.tag || github.ref }}" not in workflow
    assert "ref: ${{ inputs.notes_source_sha }}" in workflow
    assert "path: notes-source" in workflow
    assert "sparse-checkout: CHANGELOG.md" in workflow
    assert "ref: ${{ inputs.tag }}" in workflow
    assert "path: release-target" in workflow
    assert "release_notes.py check-release" in workflow
    assert '--root "$RELEASE_ROOT"' in workflow
    assert '--changelog "$NOTES_CHANGELOG"' in workflow
    assert "notes-source/CHANGELOG.md" in workflow
    assert "release-target/src/.agentbundler/packages" in workflow
    version_check = workflow.index("Validate release version contract and notes")
    build = workflow.index("Build target-native distributions")
    generated_check = workflow.index("Check generated release manifests")
    package = workflow.index("Package target-native distributions")
    assert version_check < build < generated_check < package

    backup_start = workflow.index("Preserve existing release title and notes")
    backup_end = workflow.index("Upload release repair backup")
    preflight = workflow[backup_start:backup_end]
    assert "--json tagName,name,body,isDraft,isPrerelease,assets" in preflight
    assert "check-release-identity" in preflight
    assert "--title" not in preflight
    assert (
        "release-notes-backup-${{ inputs.tag }}-"
        "${{ github.run_id }}-${{ github.run_attempt }}" in workflow
    )
    assert "retention-days: 90" in workflow
    assert "overwrite: false" in workflow
    assert "steps.release-backup-artifact.outputs.artifact-url" in workflow
    action = workflow.index("softprops/action-gh-release@")
    assert workflow.index("Upload release repair backup") < action
    assert workflow.index("Refuse automatic resume of an existing release") < action
    verification = workflow.index("Verify repaired release title, notes, and assets")
    assert action < verification
    postflight = workflow[verification:]
    assert "--json tagName,name,body,isDraft,isPrerelease,assets" in postflight
    assert "check-release-identity" in postflight
    assert '--title "$RELEASE_TAG"' in postflight
    assert "actual != expected" in postflight


def test_release_tag_prepare_and_finalize_require_reviewed_commit(
    tmp_path: Path,
) -> None:
    source_script = REPO_ROOT / "scripts/release/release-tag"
    script = tmp_path / "scripts/release/release-tag"
    script.parent.mkdir(parents=True)
    shutil.copy2(source_script, script)
    checker_source = REPO_ROOT / "src/skills/releasing-code/scripts/release_notes.py"
    checker = tmp_path / "src/skills/releasing-code/scripts/release_notes.py"
    checker.parent.mkdir(parents=True)
    shutil.copy2(checker_source, checker)

    files = {
        "agentbundle.json": {
            "version": 1,
            "distribution": {"version": "1.0.0"},
            "composition": [{"aggregate": {"metadata": {"version": "1.0.0"}}}],
        },
        "package.json": {"version": "1.0.0"},
        "src/skills/browser-automation/scripts/package.json": {"version": "1.0.0"},
        "src/.agentbundler/packages/test.json": {
            "id": "test",
            "metadata": {"version": "1.0.0"},
        },
    }
    for relative, content in files.items():
        path = tmp_path / relative
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(content, indent=2) + "\n")
    (tmp_path / "pyproject.toml").write_text(
        "[project]\n"
        'name = "test-release"\n'
        'version = "1.0.0"\n'
        'requires-python = ">=3.12"\n'
    )
    (tmp_path / "uv.lock").write_text(
        'version = 1\nrevision = 3\nrequires-python = ">=3.12"\n\n'
        '[[package]]\nname = "test-release"\nversion = "1.0.0"\n'
        'source = { virtual = "." }\n'
    )
    (tmp_path / "CHANGELOG.md").write_text("## [Unreleased]\n")
    compatibility_state = tmp_path / ".agentbundler/compatibility.json"
    compatibility_state.parent.mkdir()
    compatibility_state.write_text(
        json.dumps(
            {
                "version": 1,
                "files": [".claude-plugin/marketplace.json"],
                "pi": {"legacyPeerDeps": True},
            }
        )
        + "\n"
    )
    root_marketplace = tmp_path / ".claude-plugin/marketplace.json"
    root_marketplace.parent.mkdir()
    root_marketplace.write_text("before\n")
    (tmp_path / ".npmrc").write_text("legacy-peer-deps=true\n")
    uv = tmp_path / "bin/uv"
    uv.parent.mkdir()
    uv.write_text(
        """#!/usr/bin/env python3
from pathlib import Path
import tomllib
version = tomllib.loads(Path("pyproject.toml").read_text())["project"]["version"]
Path("uv.lock").write_text(
    'version = 1\\nrevision = 3\\nrequires-python = ">=3.12"\\n\\n'
    '[[package]]\\nname = "test-release"\\nversion = "' + version + '"\\n'
    'source = { virtual = "." }\\n'
)
"""
    )
    uv.chmod(0o755)
    (tmp_path / "Makefile").write_text(
        "build:\n"
        "\t@mkdir -p dist .claude-plugin; "
        "echo generated > dist/build.txt; "
        "echo generated > .claude-plugin/marketplace.json\n"
        "check:\n"
        '\t@test "$$FAIL_RELEASE_CHECK" != 1\n'
        "\t@echo fixture generated check passed\n"
        "ci:\n"
        "\t@echo full CI belongs to the publishing workflow; exit 99\n"
    )

    subprocess.run(["git", "init", "-q"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "config", "user.email", "test@example.com"],
        cwd=tmp_path,
        check=True,
    )
    subprocess.run(
        ["git", "config", "user.name", "Test User"], cwd=tmp_path, check=True
    )
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "-qm", "initial"], cwd=tmp_path, check=True)
    initial_head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=tmp_path,
        capture_output=True,
        check=True,
        text=True,
    ).stdout.strip()
    environment = os.environ | {"PATH": f"{uv.parent}:{os.environ['PATH']}"}
    equal_version = subprocess.run(
        ["bash", str(script), "prepare", "v1.0.0"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert equal_version.returncode != 0
    assert "must be greater than current project version" in equal_version.stderr
    assert 'version = "1.0.0"' in (tmp_path / "pyproject.toml").read_text()
    assert not subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=tmp_path,
        capture_output=True,
        check=True,
        text=True,
    ).stdout

    prepared = subprocess.run(
        ["bash", str(script), "prepare", "v1.2.3"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=True,
    )

    bundle = json.loads((tmp_path / "agentbundle.json").read_text())
    assert bundle["distribution"]["version"] == "1.2.3"
    assert bundle["composition"][0]["aggregate"]["metadata"]["version"] == "1.2.3"
    assert 'version = "1.2.3"' in (tmp_path / "uv.lock").read_text()
    assert (
        subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=tmp_path,
            capture_output=True,
            check=True,
            text=True,
        ).stdout.strip()
        == initial_head
    )
    assert not subprocess.run(
        ["git", "tag", "--list", "v1.2.3"],
        cwd=tmp_path,
        capture_output=True,
        check=True,
        text=True,
    ).stdout.strip()
    assert subprocess.run(
        ["git", "status", "--porcelain"],
        cwd=tmp_path,
        capture_output=True,
        check=True,
        text=True,
    ).stdout.strip()
    assert (
        ".claude-plugin/marketplace.json"
        in subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=tmp_path,
            capture_output=True,
            check=True,
            text=True,
        ).stdout
    )
    assert "Review CHANGELOG.md" in prepared.stdout

    changelog = tmp_path / "CHANGELOG.md"
    subprocess.run(["git", "add", "."], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "commit", "-qm", "release: v1.2.3"], cwd=tmp_path, check=True
    )
    placeholder_head = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=tmp_path,
        capture_output=True,
        check=True,
        text=True,
    ).stdout.strip()
    rejected = subprocess.run(
        ["bash", str(script), "finalize", "v1.2.3"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    assert rejected.returncode != 0
    assert "meaningful user-visible content" in rejected.stderr
    assert not subprocess.run(
        ["git", "tag", "--list", "v1.2.3"],
        cwd=tmp_path,
        capture_output=True,
        check=True,
        text=True,
    ).stdout.strip()
    assert (
        subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=tmp_path,
            capture_output=True,
            check=True,
            text=True,
        ).stdout.strip()
        == placeholder_head
    )

    changelog.write_text(
        "## [Unreleased]\n\n"
        "## [1.2.3] - 2026-06-08\n\n"
        "- Adds deterministic release validation.\n"
    )
    subprocess.run(["git", "add", "CHANGELOG.md"], cwd=tmp_path, check=True)
    subprocess.run(["git", "commit", "--amend", "--no-edit"], cwd=tmp_path, check=True)
    release_commit = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=tmp_path,
        capture_output=True,
        check=True,
        text=True,
    ).stdout.strip()

    drift_rejected = subprocess.run(
        ["bash", str(script), "finalize", "v1.2.3"],
        cwd=tmp_path,
        env=environment | {"FAIL_RELEASE_CHECK": "1"},
        capture_output=True,
        text=True,
        check=False,
    )
    assert drift_rejected.returncode != 0
    assert not subprocess.run(
        ["git", "tag", "--list", "v1.2.3"],
        cwd=tmp_path,
        capture_output=True,
        text=True,
        check=True,
    ).stdout.strip()

    subprocess.run(["git", "branch", "release-side"], cwd=tmp_path, check=True)
    subprocess.run(
        ["git", "checkout", "-qb", "mainline", "HEAD^"], cwd=tmp_path, check=True
    )
    subprocess.run(
        ["git", "merge", "--no-ff", "-qm", "merge release", "release-side"],
        cwd=tmp_path,
        check=True,
    )
    subprocess.run(
        ["git", "commit", "--allow-empty", "-qm", "post-release fix"],
        cwd=tmp_path,
        check=True,
    )
    release_commit = subprocess.run(
        ["git", "rev-parse", "HEAD"],
        cwd=tmp_path,
        capture_output=True,
        check=True,
        text=True,
    ).stdout.strip()
    finalized = subprocess.run(
        ["bash", str(script), "finalize", "v1.2.3"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=True,
    )

    assert "fixture generated check passed" in finalized.stdout
    assert "full CI belongs" not in finalized.stdout
    assert release_commit in finalized.stdout
    assert (
        subprocess.run(
            ["git", "rev-parse", "HEAD"],
            cwd=tmp_path,
            capture_output=True,
            check=True,
            text=True,
        ).stdout.strip()
        == release_commit
    )
    assert (
        subprocess.run(
            ["git", "rev-parse", "refs/tags/v1.2.3^{}"],
            cwd=tmp_path,
            capture_output=True,
            check=True,
            text=True,
        ).stdout.strip()
        == release_commit
    )
    assert not subprocess.run(
        ["git", "remote"], cwd=tmp_path, capture_output=True, check=True, text=True
    ).stdout.strip()

    remote = tmp_path.parent / f"{tmp_path.name}-origin.git"
    subprocess.run(["git", "init", "--bare", "-q", str(remote)], check=True)
    subprocess.run(
        ["git", "remote", "add", "origin", str(remote)], cwd=tmp_path, check=True
    )
    subprocess.run(
        ["git", "push", "origin", "refs/tags/v1.2.3"], cwd=tmp_path, check=True
    )
    subprocess.run(["git", "tag", "-d", "v1.2.3"], cwd=tmp_path, check=True)
    remote_before = subprocess.run(
        ["git", "ls-remote", "--refs", "origin", "refs/tags/v1.2.3"],
        cwd=tmp_path,
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    refused = subprocess.run(
        ["bash", str(script), "prepare", "v1.2.3"],
        cwd=tmp_path,
        env=environment,
        capture_output=True,
        text=True,
        check=False,
    )
    remote_after = subprocess.run(
        ["git", "ls-remote", "--refs", "origin", "refs/tags/v1.2.3"],
        cwd=tmp_path,
        capture_output=True,
        check=True,
        text=True,
    ).stdout
    assert refused.returncode != 0
    assert "already exists on remote 'origin'" in refused.stderr
    assert remote_after == remote_before
    assert (
        subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=tmp_path,
            capture_output=True,
            check=True,
            text=True,
        ).stdout
        == ""
    )


@pytest.mark.parametrize("target", list(INSTALL_ROOTS))
def test_release_doctor_runs_without_checkout(
    release_artifacts: Path, tmp_path: Path, target: str
) -> None:
    suffix = "pi.tgz" if target == "pi" else f"{target}.tar.gz"
    archive_path = release_artifacts / f"alexei-led-cc-thingz-{suffix}"
    package = tmp_path / "installed"
    package.mkdir()
    with tarfile.open(archive_path, "r:gz") as archive:
        archive.extractall(package, filter="data")
    owner = package if target == "pi" else package / "discovery"
    skill = owner / "skills" / "installation-doctor"
    script = skill / "scripts" / "doctor.py"
    assert (skill / "SKILL.md").is_file()
    empty = tmp_path / "empty"
    empty.mkdir()
    environment = {**os.environ, "PYTHONPATH": ""}
    scan_args = (
        ["--plugin-root", str(package)]
        if target in ("codex", "claude")
        else ["--skill-root", str(empty)]
    )
    result = subprocess.run(
        [sys.executable, "-B", str(script), *scan_args, "--json"],
        cwd=empty,
        env=environment,
        capture_output=True,
        text=True,
        timeout=15,
        check=True,
    )
    report = json.loads(result.stdout)
    assert set(report["canonical_packages"]) == PACKAGE_IDS
    assert "installation-doctor" in report["canonical_packages"]["discovery"]["skills"]
    assert not [item for item in report["checks"] if item["status"] == "failed"]
    assert not list(empty.iterdir())
    if target in ("codex", "claude"):
        assert {item["name"] for item in report["plugins"]} == PACKAGE_IDS
        versions = [
            item for item in report["checks"] if item["check"] == "package-version"
        ]
        assert len(versions) == len(PACKAGE_IDS)
        assert all(item["status"] == "passed" for item in versions)


def test_shipped_agent_and_skill_metadata_does_not_select_models() -> None:
    forbidden = {
        "model",
        "modelRouting",
        "provider",
        "thinking",
        "effort",
        "model_provider",
        "model_reasoning_effort",
        "fallbackModels",
    }
    source_files = [
        *REPO_ROOT.glob("src/agents/*.md"),
        *REPO_ROOT.glob("src/skills/*/SKILL.md"),
    ]
    generated_files = [
        *REPO_ROOT.glob("dist/**/agents/*.md"),
        *REPO_ROOT.glob("dist/**/skills/*/SKILL.md"),
    ]
    for path in source_files + generated_files:
        metadata = frontmatter.load(path).metadata
        assert not (forbidden & metadata.keys()), (
            f"{path}: {forbidden & metadata.keys()}"
        )

    for path in REPO_ROOT.glob("src/**/.agentbundler/targets/*.json"):
        patch = json.loads(path.read_text()).get("frontmatterPatch", {})
        assert not (forbidden & patch.keys()), f"{path}: {forbidden & patch.keys()}"

    for path in [
        *REPO_ROOT.glob(".codex/agents/*.toml"),
        *REPO_ROOT.glob("dist/**/agents/*.toml"),
    ]:
        metadata = tomllib.loads(path.read_text())
        assert not (forbidden & metadata.keys()), (
            f"{path}: {forbidden & metadata.keys()}"
        )
