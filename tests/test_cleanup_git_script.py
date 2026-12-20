from __future__ import annotations

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from conftest import REPO_ROOT

SCRIPT = REPO_ROOT / "src" / "skills" / "cleanup-git" / "scripts" / "cleanup-git.sh"


def run(
    args: list[str],
    cwd: Path,
    env: dict[str, str] | None = None,
) -> subprocess.CompletedProcess[str]:
    merged_env = os.environ.copy()
    if env:
        merged_env.update(env)
    return subprocess.run(
        args,
        cwd=cwd,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        check=False,
        env=merged_env,
    )


def git(repo: Path, *args: str, env: dict[str, str] | None = None) -> str:
    result = run(["git", *args], repo, env=env)
    assert result.returncode == 0, result.stdout
    return result.stdout


def write_commit(repo: Path, filename: str, content: str, message: str) -> None:
    (repo / filename).write_text(content)
    git(repo, "add", filename)
    git(repo, "commit", "-m", message)


def init_repo(tmp_path: Path, base: str) -> Path:
    repo = tmp_path / f"repo-{base}"
    result = run(["git", "init", "-b", base, str(repo)], tmp_path)
    assert result.returncode == 0, result.stdout
    git(repo, "config", "user.email", "test@example.com")
    git(repo, "config", "user.name", "Test User")
    write_commit(repo, "file.txt", "base\n", "base")
    return repo


def add_merged_branch(repo: Path, base: str, branch: str = "cleanup-me") -> None:
    git(repo, "checkout", "-b", branch)
    write_commit(repo, f"{branch}.txt", "work\n", branch)
    git(repo, "checkout", base)
    git(repo, "merge", "--no-ff", branch, "-m", f"merge {branch}")


def add_remote(repo: Path, tmp_path: Path, *, name: str = "origin") -> Path:
    origin = tmp_path / f"{name}.git"
    result = run(["git", "clone", "--bare", str(repo), str(origin)], tmp_path)
    assert result.returncode == 0, result.stdout
    git(repo, "remote", "add", name, str(origin))
    git(repo, "fetch", name)
    git(repo, "remote", "set-head", name, "-a")
    return origin


def set_upstream(repo: Path, branch: str, remote: str = "origin") -> None:
    git(repo, "branch", "--set-upstream-to", f"{remote}/{branch}", branch)


def create_worktree(repo: Path, tmp_path: Path, branch: str) -> Path:
    worktree = tmp_path / f"wt-{branch.replace('/', '-')}"
    result = run(["git", "worktree", "add", str(worktree), branch], repo)
    assert result.returncode == 0, result.stdout
    return worktree


def create_detached_worktree(repo: Path, tmp_path: Path, rev: str = "HEAD") -> Path:
    worktree = tmp_path / f"wt-detached-{rev.replace('/', '-')}"
    result = run(["git", "worktree", "add", "--detach", str(worktree), rev], repo)
    assert result.returncode == 0, result.stdout
    return worktree


def make_gh_stub(tmp_path: Path, merged_heads: dict[str, str]) -> dict[str, str]:
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    script = bin_dir / "gh"
    script.write_text(f"""#!/usr/bin/env python3
import subprocess
import sys

heads = {merged_heads!r}
if sys.argv[1:3] != ["pr", "view"] or sys.argv[3] not in heads:
    sys.exit(1)
merge = subprocess.check_output(["git", "rev-parse", "main"], text=True).strip()
print("MERGED", heads[sys.argv[3]], "main", merge, sep="\\t")
""")
    script.chmod(0o755)
    return {"PATH": f"{bin_dir}:{os.environ['PATH']}"}


@pytest.mark.parametrize("base", ["main", "master", "trunk"])
def test_detects_mainstream_base_branches(tmp_path: Path, base: str) -> None:
    repo = init_repo(tmp_path, base)
    add_merged_branch(repo, base)

    result = run([str(SCRIPT)], repo, env={"PATH": "/usr/bin:/bin"})

    assert result.returncode == 0, result.stdout
    assert f"base branch: {base}" in result.stdout
    assert "delete cleanup-me (merged)" in result.stdout
    assert "would: git branch -d cleanup-me" in result.stdout
    assert f"delete {base}" not in result.stdout


def test_apply_deletes_merged_branch(tmp_path: Path) -> None:
    repo = init_repo(tmp_path, "master")
    add_merged_branch(repo, "master")

    result = run([str(SCRIPT), "--apply"], repo)

    assert result.returncode == 0, result.stdout
    assert "Deleted branch cleanup-me" in result.stdout
    branches = git(repo, "branch", "--format=%(refname:short)").splitlines()
    assert branches == ["master"]


def test_apply_refuses_when_fetch_prune_fails(tmp_path: Path) -> None:
    repo = init_repo(tmp_path, "main")
    git(repo, "remote", "add", "origin", str(tmp_path / "missing.git"))

    result = run([str(SCRIPT), "--apply"], repo)

    assert result.returncode == 1
    assert "refusing apply with stale refs" in result.stdout


def test_remote_default_branch_wins_over_local_fallback_order(tmp_path: Path) -> None:
    repo = init_repo(tmp_path, "main")
    git(repo, "branch", "master")
    origin = tmp_path / "origin.git"
    result = run(["git", "clone", "--bare", str(repo), str(origin)], tmp_path)
    assert result.returncode == 0, result.stdout
    result = run(
        ["git", "--git-dir", str(origin), "symbolic-ref", "HEAD", "refs/heads/master"],
        tmp_path,
    )
    assert result.returncode == 0, result.stdout
    git(repo, "remote", "add", "origin", str(origin))
    git(repo, "fetch", "origin")
    git(repo, "remote", "set-head", "origin", "-a")

    result = run([str(SCRIPT)], repo)

    assert result.returncode == 0, result.stdout
    assert "base branch: origin/master" in result.stdout


def test_removes_squash_merged_pr_worktree_when_gh_confirms_merged(
    tmp_path: Path,
) -> None:
    repo = init_repo(tmp_path, "main")
    branch = "cleanup-me"
    git(repo, "checkout", "-b", branch)
    write_commit(repo, f"{branch}.txt", "work\n", branch)
    pr_head = git(repo, "rev-parse", branch).strip()
    git(repo, "checkout", "main")
    git(repo, "merge", "--squash", branch)
    git(repo, "commit", "-m", f"squash {branch}")
    worktree = create_worktree(repo, tmp_path, branch)
    env = make_gh_stub(tmp_path, {branch: pr_head})

    result = run([str(SCRIPT)], repo, env=env)

    assert result.returncode == 0, result.stdout
    assert f"remove {worktree} ({branch}, PR merged)" in result.stdout
    assert f"skip {branch} (in worktree)" in result.stdout


def test_missing_pr_falls_back_to_git_ancestry(tmp_path: Path) -> None:
    repo = init_repo(tmp_path, "main")
    add_merged_branch(repo, "main")
    git(repo, "checkout", "-b", "feature")
    write_commit(repo, "feature.txt", "feature\n", "feature")
    git(repo, "checkout", "main")

    result = run([str(SCRIPT)], repo, env=make_gh_stub(tmp_path, {}))

    assert result.returncode == 0, result.stdout
    assert "delete cleanup-me (merged)" in result.stdout
    assert "skip feature (active)" in result.stdout


def test_removes_upstream_gone_branch(tmp_path: Path) -> None:
    repo = init_repo(tmp_path, "main")
    add_remote(repo, tmp_path)
    git(repo, "checkout", "-b", "gone-branch")
    git(repo, "push", "-u", "origin", "gone-branch")
    git(repo, "reset", "--hard", "main")
    git(repo, "checkout", "main")
    git(repo, "push", "origin", "--delete", "gone-branch")
    git(repo, "fetch", "origin", "--prune")

    result = run([str(SCRIPT)], repo)

    assert result.returncode == 0, result.stdout
    assert "delete gone-branch (merged)" in result.stdout


def test_keeps_dirty_worktree(tmp_path: Path) -> None:
    repo = init_repo(tmp_path, "main")
    branch = "dirty-branch"
    git(repo, "checkout", "-b", branch)
    write_commit(repo, "dirty.txt", "clean\n", "dirty")
    git(repo, "checkout", "main")
    add_remote(repo, tmp_path)
    git(repo, "push", "-u", "origin", branch)
    worktree = create_worktree(repo, tmp_path, branch)
    (worktree / "dirty.txt").write_text("dirty\n")

    result = run([str(SCRIPT)], repo)

    assert result.returncode == 0, result.stdout
    assert f"KEEP {worktree} ({branch}, dirty)" in result.stdout


def test_skips_protected_and_current_branch(tmp_path: Path) -> None:
    repo = init_repo(tmp_path, "main")
    git(repo, "checkout", "-b", "feature")

    result = run([str(SCRIPT)], repo)

    assert result.returncode == 0, result.stdout
    assert "skip main (protected)" in result.stdout
    assert "skip feature (current branch)" in result.stdout


def test_squash_cleanup_deletes_only_proven_pr_tips(tmp_path: Path) -> None:
    repo = init_repo(tmp_path, "main")
    git(repo, "checkout", "-b", "merged")
    write_commit(repo, "work.txt", "work\n", "work")
    tip = git(repo, "rev-parse", "HEAD").strip()
    git(repo, "checkout", "main")
    git(repo, "merge", "--squash", "merged")
    git(repo, "commit", "-m", "squash work")

    # Same local work, but only one branch has a reachable PR head.
    git(repo, "checkout", "-b", "ahead", "merged")
    write_commit(repo, "after.txt", "after\n", "after merge")
    git(repo, "branch", "unknown")
    git(repo, "checkout", "main")
    env = make_gh_stub(tmp_path, {"merged": tip, "ahead": tip, "unknown": "f" * 40})

    result = run([str(SCRIPT), "--apply"], repo, env=env)

    assert result.returncode == 0, result.stdout
    assert "KEEP ahead (PR merged, 1 ahead" in result.stdout
    assert "KEEP unknown (PR merged, ahead unknown" in result.stdout
    assert "git fetch" in result.stdout and "--force" in result.stdout
    assert set(git(repo, "branch", "--format=%(refname:short)").splitlines()) == {
        "main",
        "ahead",
        "unknown",
    }

    forced = run(
        [str(SCRIPT), "--apply", "--force", "--branch", "unknown"], repo, env=env
    )
    assert forced.returncode == 0, forced.stdout
    assert "-d refused" not in forced.stdout
    assert set(git(repo, "branch", "--format=%(refname:short)").splitlines()) == {
        "main",
        "ahead",
    }


def test_ancestor_merged_branch_autoescalates_to_D_when_d_refuses(
    tmp_path: Path,
) -> None:
    """Proven-safe path (ahead==0 via verified ref) keeps the -d-then-D
    escalation: git branch -d checks HEAD, not the base branch, so -d can
    still refuse and -D must fire automatically."""
    repo = init_repo(tmp_path, "main")
    git(repo, "checkout", "-b", "other")
    git(repo, "checkout", "main")
    add_merged_branch(repo, "main")
    git(repo, "checkout", "other")

    result = run([str(SCRIPT), "--apply"], repo)

    assert result.returncode == 0, result.stdout
    assert "-d refused after cleanup proof" in result.stdout
    assert "deleting with -D" in result.stdout
    branches = git(repo, "branch", "--format=%(refname:short)").splitlines()
    assert "cleanup-me" not in branches


def test_locked_worktree_removal_failure_still_processes_branches(
    tmp_path: Path,
) -> None:
    """Pin: a single failing `git worktree remove` (e.g. a locked worktree)
    must not abort the script under `set -euo pipefail`. Pre-fix, the failure
    kills the `list_worktrees | while ...` subshell and the pipeline's
    non-zero status aborts the script before the `== branches ==` section
    runs, even though `branch-only` is independently eligible for deletion."""
    repo = init_repo(tmp_path, "main")
    add_merged_branch(repo, "main", "wt-branch")
    worktree = create_worktree(repo, tmp_path, "wt-branch")
    git(repo, "worktree", "lock", str(worktree))
    add_merged_branch(repo, "main", "branch-only")

    result = run([str(SCRIPT), "--apply"], repo)

    assert result.returncode == 0, result.stdout
    assert f"KEEP {worktree} (wt-branch, locked)" in result.stdout
    assert "== branches ==" in result.stdout
    assert "Deleted branch branch-only" in result.stdout
    branches = git(repo, "branch", "--format=%(refname:short)").splitlines()
    assert "branch-only" not in branches
    assert "wt-branch" in branches


def test_prunes_stale_worktree_and_deletes_its_branch(tmp_path: Path) -> None:
    repo = init_repo(tmp_path, "main")
    branch = "stale-branch"
    git(repo, "checkout", "-b", branch)
    write_commit(repo, f"{branch}.txt", "work\n", branch)
    git(repo, "checkout", "main")
    git(repo, "merge", "--squash", branch)
    git(repo, "commit", "-m", f"squash {branch}")
    worktree = create_worktree(repo, tmp_path, branch)
    shutil.rmtree(worktree)

    preview = run([str(SCRIPT)], repo)

    assert preview.returncode == 0, preview.stdout
    assert "prune worktrees/wt-stale-branch:" in preview.stdout
    assert "would: git worktree prune" in preview.stdout
    assert f"delete {branch} (squash merged)" in preview.stdout

    result = run([str(SCRIPT), "--apply"], repo)

    assert result.returncode == 0, result.stdout
    branches = git(repo, "branch", "--format=%(refname:short)").splitlines()
    assert branch not in branches
    assert "prunable" not in git(repo, "worktree", "list", "--porcelain")


def test_removes_clean_detached_worktree_at_merged_commit(tmp_path: Path) -> None:
    repo = init_repo(tmp_path, "main")
    worktree = create_detached_worktree(repo, tmp_path, "main")

    preview = run([str(SCRIPT)], repo)

    assert preview.returncode == 0, preview.stdout
    assert f"remove {worktree} (DETACHED, merged)" in preview.stdout

    result = run([str(SCRIPT), "--apply"], repo)

    assert result.returncode == 0, result.stdout
    assert not worktree.exists()
    assert str(worktree) not in git(repo, "worktree", "list", "--porcelain")


def test_removes_clean_detached_worktree_at_squash_merged_commit(
    tmp_path: Path,
) -> None:
    repo = init_repo(tmp_path, "main")
    branch = "squashed"
    git(repo, "checkout", "-b", branch)
    write_commit(repo, f"{branch}.txt", "work\n", branch)
    git(repo, "checkout", "main")
    git(repo, "merge", "--squash", branch)
    git(repo, "commit", "-m", f"squash {branch}")
    worktree = create_detached_worktree(repo, tmp_path, branch)

    result = run([str(SCRIPT), "--apply"], repo)

    assert result.returncode == 0, result.stdout
    assert not worktree.exists()


def test_keeps_detached_worktree_with_unmerged_commit(tmp_path: Path) -> None:
    repo = init_repo(tmp_path, "main")
    branch = "open-work"
    git(repo, "checkout", "-b", branch)
    write_commit(repo, "open.txt", "work\n", branch)
    git(repo, "checkout", "main")
    worktree = create_detached_worktree(repo, tmp_path, branch)

    result = run([str(SCRIPT)], repo)

    assert result.returncode == 0, result.stdout
    assert f"KEEP {worktree} (DETACHED, unmerged)" in result.stdout


def test_keeps_dirty_detached_worktree(tmp_path: Path) -> None:
    repo = init_repo(tmp_path, "main")
    worktree = create_detached_worktree(repo, tmp_path, "main")
    (worktree / "scratch.txt").write_text("valuable\n")

    result = run([str(SCRIPT)], repo)

    assert result.returncode == 0, result.stdout
    assert f"KEEP {worktree} (DETACHED, dirty)" in result.stdout


def make_ignored_only_worktree(repo: Path, tmp_path: Path, branch: str) -> Path:
    (repo / ".gitignore").write_text(".venv/\nnode_modules/\n")
    git(repo, "add", ".gitignore")
    git(repo, "commit", "-m", "ignore")
    add_merged_branch(repo, "main", branch)
    worktree = create_worktree(repo, tmp_path, branch)
    for name in (".venv", "node_modules"):
        (worktree / name).mkdir()
        (worktree / name / "file").write_text("x\n")
    return worktree


def test_reports_ignored_only_worktree_as_ignored_not_dirty(tmp_path: Path) -> None:
    """Regression: a worktree holding only gitignored files (.venv,
    node_modules) was reported as 'dirty' like real uncommitted changes."""
    repo = init_repo(tmp_path, "main")
    worktree = make_ignored_only_worktree(repo, tmp_path, "ignored-only")

    result = run([str(SCRIPT), "--apply"], repo)

    assert result.returncode == 0, result.stdout
    assert f"KEEP {worktree} (ignored-only, only ignored files:" in result.stdout
    assert ".venv/" in result.stdout
    assert "node_modules/" in result.stdout
    assert "(ignored-only, dirty)" not in result.stdout
    assert worktree.exists()


def test_reports_untracked_file_as_dirty_even_with_ignored_files(
    tmp_path: Path,
) -> None:
    repo = init_repo(tmp_path, "main")
    worktree = make_ignored_only_worktree(repo, tmp_path, "real-change")
    (worktree / "notes.txt").write_text("untracked\n")

    result = run([str(SCRIPT), "--apply"], repo)

    assert f"KEEP {worktree} (real-change, dirty)" in result.stdout
    assert "only ignored files" not in result.stdout
    assert worktree.exists()


def test_force_branch_discards_ignored_only_worktree(tmp_path: Path) -> None:
    repo = init_repo(tmp_path, "main")
    worktree = make_ignored_only_worktree(repo, tmp_path, "ignored-only")

    result = run([str(SCRIPT), "--apply", "--force", "--branch", "ignored-only"], repo)

    assert result.returncode == 0, result.stdout
    assert "discarding ignored files: .venv/, node_modules/" in result.stdout
    assert not worktree.exists()
    branches = git(repo, "branch", "--format=%(refname:short)").splitlines()
    assert "ignored-only" not in branches
