"""CI smoke tests for the direct Agent Bundler build."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from pathlib import Path

from conftest import REPO_ROOT as _REPO_ROOT


def _hash_tree(root: Path) -> dict[str, str]:
    digests: dict[str, str] = {}
    for path in sorted(root.rglob("*")):
        if not path.is_file() or path.is_symlink():
            continue
        if "__pycache__" in path.parts or path.suffix == ".pyc":
            continue
        digests[str(path.relative_to(root))] = hashlib.sha256(
            path.read_bytes()
        ).hexdigest()
    return digests


def test_agbun_build_is_idempotent(tmp_path: Path) -> None:
    # Workers read the checkout's dist concurrently; build only in this sandbox.
    shutil.copytree(
        _REPO_ROOT / "src",
        tmp_path / "src",
        ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
    )
    for name in ("agentbundle.json", "package.json"):
        shutil.copy2(_REPO_ROOT / name, tmp_path / name)
    dist = tmp_path / "dist"
    subprocess.run(["agbun", "build", "--root", str(tmp_path)], check=True)
    before = _hash_tree(dist)
    subprocess.run(["agbun", "build", "--root", str(tmp_path)], check=True)
    assert before == _hash_tree(dist)
    subprocess.run(["agbun", "check", "--root", str(tmp_path)], check=True)
