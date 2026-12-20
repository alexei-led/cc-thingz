"""Legacy repository-root install compatibility contracts."""

from __future__ import annotations

import json
import os
import shutil
import subprocess
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Any

import pytest
from conftest import REPO_ROOT

PI_SUBAGENTS_PACKAGE = "npm:pi-subagents"


def _json(path: Path) -> dict[str, Any]:
    return json.loads(path.read_text())


@pytest.mark.parametrize(
    ("marketplace", "manifest"),
    [
        (".claude-plugin/marketplace.json", ".claude-plugin/plugin.json"),
        (".agents/plugins/marketplace.json", ".codex-plugin/plugin.json"),
        (".cursor-plugin/marketplace.json", ".cursor-plugin/plugin.json"),
    ],
)
def test_root_marketplace_sources_are_installable_plugin_roots(
    marketplace: str, manifest: str
) -> None:
    root_path = REPO_ROOT / marketplace
    plugins = _json(root_path)["plugins"]
    assert plugins
    for plugin in plugins:
        source = plugin["source"]
        relative = source if isinstance(source, str) else source["path"]
        assert (REPO_ROOT / relative.removeprefix("./") / manifest).is_file()


def test_root_codex_project_agents_match_generated_profiles() -> None:
    generated = REPO_ROOT / "dist/codex/.codex/agents"
    compatibility = REPO_ROOT / ".codex/agents"
    expected = {path.name: path.read_bytes() for path in generated.glob("*.toml")}
    actual = {path.name: path.read_bytes() for path in compatibility.glob("*.toml")}
    assert actual == expected


def test_root_pi_resources_exist() -> None:
    root = _json(REPO_ROOT / "package.json")
    for resource in (
        *root["pi"]["extensions"],
        *root["pi"]["skills"],
        *root["pi"]["subagents"]["agents"],
    ):
        assert (REPO_ROOT / resource.removeprefix("./")).exists(), resource


def _isolated_environment(tmp_path: Path) -> dict[str, str]:
    environment = os.environ.copy()
    for key in tuple(environment):
        if key.startswith("PI_SUBAGENT_"):
            environment.pop(key)
    environment.update(
        {
            "HOME": str(tmp_path / "home"),
            "CLAUDE_CONFIG_DIR": str(tmp_path / "claude"),
            "CODEX_HOME": str(tmp_path / "codex"),
            "PI_CODING_AGENT_DIR": str(tmp_path / "pi-agent"),
            "XDG_CACHE_HOME": str(tmp_path / "cache"),
            "XDG_CONFIG_HOME": str(tmp_path / "config"),
            "PI_OFFLINE": "1",
        }
    )
    for key in (
        "HOME",
        "CLAUDE_CONFIG_DIR",
        "CODEX_HOME",
        "PI_CODING_AGENT_DIR",
        "XDG_CACHE_HOME",
        "XDG_CONFIG_HOME",
    ):
        Path(environment[key]).mkdir(parents=True, exist_ok=True)
    return environment


@pytest.mark.parametrize("target", ["claude", "codex", "grok"])
def test_repository_root_marketplace_registers_from_local_path(
    tmp_path: Path, target: str
) -> None:
    executable = shutil.which(target)
    if executable is None:
        pytest.skip(f"{target} CLI is not installed")

    environment = _isolated_environment(tmp_path)
    project = tmp_path / "project"
    project.mkdir()
    arguments = [executable, "plugin", "marketplace", "add", str(REPO_ROOT)]
    if target == "codex":
        arguments.append("--json")
    subprocess.run(
        arguments,
        cwd=project,
        env=environment,
        check=True,
        timeout=30,
    )

    install_commands = {
        "claude": [
            executable,
            "plugin",
            "install",
            "browser@alexei-led-cc-thingz",
            "--scope",
            "local",
        ],
        "codex": [
            executable,
            "plugin",
            "add",
            "browser@alexei-led-cc-thingz",
            "--json",
        ],
        "grok": [
            executable,
            "plugin",
            "install",
            str(REPO_ROOT / "dist/claude/browser"),
            "--trust",
        ],
    }
    subprocess.run(
        install_commands[target],
        cwd=project,
        env=environment,
        check=True,
        timeout=30,
    )


def _installed_pi_commands(
    pi: str, environment: dict[str, str], project: Path
) -> dict[str, dict[str, Any]]:
    rpc = subprocess.run(
        [pi, "--mode", "rpc", "--no-session"],
        cwd=project,
        env=environment,
        input='{"type":"get_commands"}\n',
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert rpc.returncode == 0, rpc.stderr
    responses = [json.loads(line) for line in rpc.stdout.splitlines() if line.strip()]
    commands = next(
        (
            response["data"]["commands"]
            for response in responses
            if response.get("type") == "response"
            and response.get("command") == "get_commands"
        ),
        [],
    )
    by_name = {command["name"]: command for command in commands}
    assert {"permissions", "plan", "skill:fixing-code"} <= by_name.keys()
    assert (
        "/dist/pi/skills/fixing-code/SKILL.md"
        in by_name["skill:fixing-code"]["sourceInfo"]["path"]
    )
    return by_name


def test_repository_root_pi_package_loads_commands_from_local_path(
    tmp_path: Path,
) -> None:
    pi = shutil.which("pi")
    if pi is None:
        pytest.skip("Pi CLI is not installed")

    project = tmp_path / "project"
    project.mkdir()
    environment = _isolated_environment(tmp_path)
    subprocess.run(
        [pi, "install", str(REPO_ROOT), "--approve"],
        cwd=project,
        env=environment,
        check=True,
        timeout=30,
    )
    _installed_pi_commands(pi, environment, project)


def test_repository_root_pi_package_loads_from_git_checkout(tmp_path: Path) -> None:
    pi = shutil.which("pi")
    if pi is None:
        pytest.skip("Pi CLI is not installed")

    git_environment = os.environ.copy()
    for key in tuple(git_environment):
        if key.startswith("GIT_"):
            git_environment.pop(key)

    # Background maintenance can expose temporary pack names to the HTTP clone.
    git_environment.update(
        {
            "GIT_CONFIG_GLOBAL": os.devnull,
            "GIT_CONFIG_NOSYSTEM": "1",
            "GIT_CONFIG_COUNT": "2",
            "GIT_CONFIG_KEY_0": "maintenance.auto",
            "GIT_CONFIG_VALUE_0": "false",
            "GIT_CONFIG_KEY_1": "gc.auto",
            "GIT_CONFIG_VALUE_1": "0",
        }
    )
    source = tmp_path / "source"
    source.mkdir()
    shutil.copy2(REPO_ROOT / "package.json", source / "package.json")
    shutil.copytree(REPO_ROOT / "dist/pi", source / "dist/pi")
    subprocess.run(
        ["git", "init", "--quiet", str(source)], env=git_environment, check=True
    )
    subprocess.run(
        ["git", "-C", str(source), "add", "."], env=git_environment, check=True
    )
    subprocess.run(
        [
            "git",
            "-C",
            str(source),
            "-c",
            "user.name=cc-thingz test",
            "-c",
            "user.email=test@example.com",
            "commit",
            "--quiet",
            "-m",
            "root compatibility fixture",
        ],
        env=git_environment,
        check=True,
    )
    # A transport clone packs the objects instead of serving each file over HTTP.
    public = tmp_path / "public"
    bare = public / "test/cc-thingz.git"
    bare.parent.mkdir(parents=True)
    subprocess.run(
        ["git", "clone", "--quiet", "--bare", "--no-local", str(source), str(bare)],
        env=git_environment,
        check=True,
    )
    subprocess.run(
        ["git", "-C", str(bare), "update-server-info"],
        env=git_environment,
        check=True,
    )

    environment = _isolated_environment(tmp_path / "git-install")
    environment.pop("PI_OFFLINE")
    environment["GIT_TERMINAL_PROMPT"] = "0"
    subprocess.run(
        [pi, "install", PI_SUBAGENTS_PACKAGE, "--approve"],
        cwd=tmp_path,
        env=environment,
        check=True,
        timeout=60,
    )
    handler = partial(SimpleHTTPRequestHandler, directory=public)
    with ThreadingHTTPServer(("127.0.0.1", 0), handler) as server:
        worker = Thread(target=server.serve_forever)
        worker.start()
        try:
            url = f"http://127.0.0.1:{server.server_port}/test/cc-thingz.git"
            subprocess.run(
                [pi, "install", url, "--approve"],
                cwd=tmp_path,
                env=environment,
                check=True,
                timeout=180,
            )
        finally:
            server.shutdown()
            worker.join()

    clone = Path(environment["PI_CODING_AGENT_DIR"]) / "git/127.0.0.1/test/cc-thingz"
    assert clone.is_dir()
    commands = _installed_pi_commands(pi, environment, tmp_path)
    assert (
        "/npm/node_modules/pi-subagents/"
        in commands["subagents-doctor"]["sourceInfo"]["path"]
    )
