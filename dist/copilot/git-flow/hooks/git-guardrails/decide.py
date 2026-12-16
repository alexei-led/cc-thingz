#!/usr/bin/env python3
"""git-guardrails decision engine.

hook.sh forks this once, only for commands that contain a "git" word, and
translates its verdict into the hook's exit code / Pi JSON contract. This
process does the actual analysis: it tokenizes the command with shlex and
evaluates each git invocation's argv directly against a destructive-op
table, and verifies merge status for the "clean up merged work" exception
by shelling out to `git` (never another python3 process). A git
invocation is found by scanning every token position within a statement,
not only recognized command-start positions, so an unrecognized wrapper
(nice, timeout N, strace, ...) can never hide it from evaluation; `eval`
and `bash|sh|zsh|dash -c` are unwrapped one level so a *quoted* nested
command is tokenized too, while an ordinary quoted argument (a commit
message, a heredoc body) is not.

This is a mistake guard, not a shell sandbox: shlex tokenizes text, it does
not expand variables, globs, or git aliases, and heredoc bodies are stripped
rather than interpreted. A git call that opens a `$(...)`, backtick, or
`<(...)` substitution is still found; git hidden in a variable or alias is
not. A command this script cannot confidently parse is blocked (fail
closed) rather than silently allowed.

Command-name comparisons (`git`, and the `bash|sh|zsh|dash` interpreter set
for `-c` unwrapping) are case-insensitive: on macOS's default
case-insensitive filesystem, `GIT reset --hard` and `BASH -c 'GIT ...'`
resolve to and run the real binaries. Subcommands and flags (`RESET`,
`--Force`) are not: git's own argument parser resolves those from a fixed
table, not the filesystem, so case there is not a bypass.

Limit: `cd`/`pushd`/`popd` tracking understands a plain `cd <literal-path>`
only; anything else (bare `cd`, `cd -`, `pushd`, `popd`, a variable)
permanently loses directory trust for the rest of the command, so any later
merge-verified cleanup in it blocks. Upgrade trigger: a reported false
positive from one of those forms.

Input: environment variables set by hook.sh (GG_COMMAND, GG_CWD,
GG_ALLOW_FORCE_PUSH, GG_PATTERNS). Output: stdout is always exactly one of

    ALLOW
    BLOCK\n<rule description>\n<0 or 1: show the cleanup-allowed hint>

Exit code is always 0 once a decision is printed; a non-zero exit or empty
stdout means an unhandled bug, which hook.sh also treats as fail-closed
BLOCK.
"""

from __future__ import annotations

import json
import os
import re
import shlex
import subprocess
import sys
import time

SEPARATORS = {";", "&&", "||", "|", "&", "\n"}

# Known wrapper/keyword tokens that may precede `cd`/`pushd`/`popd` within
# one statement. Git itself is found by scanning every token position (see
# walk()), so this set no longer gates git detection - only cwd tracking,
# where an unrecognized wrapper is merely conservative, never unsafe.
STRIP_PREFIXES = {
    "do",
    "then",
    "else",
    "elif",
    "if",
    "while",
    "until",
    "!",
    "time",
    "sudo",
    "env",
    "xargs",
    "command",
    "{",
    "(",
}
VAR_ASSIGNMENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
SHELL_DASH_C = re.compile(r"^-[A-Za-z]*c[A-Za-z]*$")
INTERPRETERS = {"bash", "sh", "zsh", "dash"}

GLOBAL_VALUE_OPTS = {
    "-C",
    "-c",
    "--git-dir",
    "--work-tree",
    "--namespace",
    "--config-env",
    "--super-prefix",
}
GLOBAL_FLAGS = {
    "--no-pager",
    "--paginate",
    "-P",
    "-p",
    "--bare",
    "--no-replace-objects",
    "--literal-pathspecs",
    "--glob-pathspecs",
    "--noglob-pathspecs",
    "--icase-pathspecs",
    "--no-optional-locks",
}
CLEANUP_SUBCOMMANDS = {"branch", "worktree"}
CLEANUP_POLICIES = {"strict", "relaxed"}
PROTECTED_BRANCHES = {"main", "master", "trunk", "develop", "dev"}
APPROVAL_VALUE = re.compile(r"^cc-thingz\.cleanupApproved=([0-9a-f]{40}|[0-9a-f]{64})$")


class ParseError(Exception):
    """The command could not be safely tokenized; the caller fails closed."""


def strip_heredocs(text: str) -> str:
    """Blanks heredoc bodies so quoted git-sounding text inside is never
    tokenized as a real command. Keeps the opening `<<[-~]WORD` line."""
    start_re = re.compile(r"<<([-~]?)[ \t]*(['\"]?)([A-Za-z_][A-Za-z0-9_]*)\2")
    out: list[str] = []
    i = 0
    while True:
        match = start_re.search(text, i)
        if not match:
            out.append(text[i:])
            break
        out.append(text[i : match.end()])
        dash_or_tilde, word = match.group(1), match.group(3)
        line_end = text.find("\n", match.end())
        if line_end == -1:
            # No newline after the opener: nothing left to safely tokenize.
            break
        body_start = line_end + 1
        indent = r"[ \t]*" if dash_or_tilde else ""
        terminator = re.compile(rf"^{indent}{re.escape(word)}[ \t]*$", re.MULTILINE)
        term_match = terminator.search(text, body_start)
        if not term_match:
            # Unterminated heredoc: drop the rest rather than tokenize a
            # body that was never meant to run as commands.
            break
        out.append("\n")
        i = term_match.end()
    return "".join(out)


def tokenize(text: str) -> list[str]:
    lexer = shlex.shlex(text, posix=True, punctuation_chars=";&|\n")
    lexer.whitespace_split = True
    lexer.whitespace = " \t\r"
    try:
        return list(lexer)
    except ValueError as exc:
        raise ParseError(str(exc)) from exc


def split_statements(tokens: list[str]) -> list[list[str]]:
    spans: list[list[str]] = []
    start = 0
    for i, token in enumerate(tokens):
        if token in SEPARATORS:
            if i > start:
                spans.append(tokens[start:i])
            start = i + 1
    if start < len(tokens):
        spans.append(tokens[start:])
    return spans


class Ctx:
    """Tracks the working directory `cd` would leave a statement in, and
    whether that directory can still be trusted for merge verification."""

    def __init__(self, cwd: str, trusted: bool, projects: dict | None = None) -> None:
        self.cwd = cwd
        self.trusted = trusted
        self.projects = projects or {}

    def copy(self) -> Ctx:
        return Ctx(self.cwd, self.trusted, self.projects)


def handle_cd(base: str, rest: list[str], ctx: Ctx) -> None:
    if base in ("pushd", "popd"):
        ctx.trusted = False
        return
    args = rest[1:]
    if len(args) != 1 or args[0].startswith("-"):
        ctx.trusted = False
        return
    target = args[0]
    ctx.cwd = target if os.path.isabs(target) else os.path.join(ctx.cwd, target)


def shell_dash_c_script(span: list[str], j: int) -> str | None:
    """True when span[j] is bash|sh|zsh|dash, span[j+1] is a -c-family
    flag (possibly after other shell options). Extra tokens after the
    script are shell positional parameters, not part of the script."""
    for i in range(j + 1, len(span) - 1):
        if SHELL_DASH_C.fullmatch(span[i]):
            return span[i + 1]
        if not span[i].startswith("-"):
            return None
    return None


def parse_global_opts(
    tokens: list[str], base_dir: str
) -> tuple[str, bool, list[str], str | None]:
    """Returns effective cwd, trust, remaining argv, and command-local consent."""
    i = 1  # tokens[0] == "git"
    dir_ = base_dir
    trusted = True
    approved_tip = None
    while i < len(tokens):
        token = tokens[i]
        if token in GLOBAL_VALUE_OPTS:
            if i + 1 >= len(tokens):
                raise ParseError("git global option missing a value")
            value = tokens[i + 1]
            if token == "-C":
                dir_ = value if os.path.isabs(value) else os.path.join(dir_, value)
            elif token == "-c" and (match := APPROVAL_VALUE.fullmatch(value)):
                if approved_tip is not None:
                    trusted = False
                approved_tip = match.group(1)
            else:
                trusted = False
            i += 2
            continue
        long_opt = next(
            (
                opt
                for opt in GLOBAL_VALUE_OPTS
                if opt.startswith("--") and token.startswith(opt + "=")
            ),
            None,
        )
        if long_opt is not None:
            trusted = False
            i += 1
            continue
        if token in GLOBAL_FLAGS:
            i += 1
            continue
        if token.startswith(("-C", "-c")) and len(token) > 2:
            value = token[2:]
            if token.startswith("-C"):
                dir_ = value if os.path.isabs(value) else os.path.join(dir_, value)
            elif match := APPROVAL_VALUE.fullmatch(value):
                if approved_tip is not None:
                    trusted = False
                approved_tip = match.group(1)
            else:
                trusted = False
            i += 1
            continue
        break
    return dir_, trusted, tokens[i:], approved_tip


def is_short_force_cluster(arg: str) -> bool:
    """A combined short-option cluster like -f, -fd, -xfd (never --long)."""
    return arg.startswith("-") and not arg.startswith("--") and "f" in arg[1:]


def is_branch_force_delete_cluster(arg: str) -> bool:
    """-D, or a combined short cluster with both d (delete) and f (force),
    such as -fd/-df/-Df - git-branch bundles short options like these."""
    if not (arg.startswith("-") and not arg.startswith("--")):
        return False
    letters = arg[1:]
    return "D" in letters or ("d" in letters and "f" in letters)


def normalize_guarded_options(subcommand: str, args: list[str]) -> list[str]:
    guarded = {
        "clean": ("--force",),
        "branch": ("--delete", "--force"),
        "push": ("--force", "--force-with-lease", "--mirror"),
        "restore": ("--worktree",),
    }.get(subcommand, ())
    result = []
    after_separator = False
    for arg in args:
        if arg == "--":
            after_separator = True
        elif not after_separator and arg.startswith("--") and "=" not in arg:
            matches = [option for option in guarded if option.startswith(arg)]
            if matches and arg not in guarded:
                # Treat ambiguous prefixes as dangerous.
                arg = max(matches, key=len)
        result.append(arg)
    return result


def classify(subcommand: str, args: list[str]) -> tuple[str, list[str] | str | None]:
    """Evaluates one git subcommand's argv against the destructive-op
    table. Returns (kind, info):

        safe              info=None
        block             info=human-readable rule text
        cleanup-branch     info=branch names to verify as merged
        cleanup-worktree    info=the worktree path to verify as merged
    """
    if subcommand == "reset":
        if "--hard" in args:
            return "block", "git reset --hard"
        return "safe", None
    if subcommand == "clean":
        options = args[: args.index("--")] if "--" in args else args
        # Accept explicit previews only when no option can negate dry-run.
        flags = [opt for opt in options if opt.startswith("-")]
        if any(opt in ("-n", "--dry-run") for opt in flags) and all(
            opt
            in ("-n", "--dry-run", "-f", "--force", "-d", "-x", "-X", "-q", "--quiet")
            for opt in flags
        ):
            return "safe", None
        if "--force" in args or any(is_short_force_cluster(a) for a in args):
            return "block", "git clean --force"
        return "safe", None
    if subcommand == "branch":
        wants_force_delete = (
            "-D" in args
            or (
                any(a in ("-d", "--delete") for a in args)
                and any(a in ("-f", "--force") for a in args)
            )
            or any(is_branch_force_delete_cluster(a) for a in args)
        )
        if not wants_force_delete:
            return "safe", None
        names = [
            a
            for a in args
            if a not in ("-D", "-d", "-f", "--delete", "--force", "-q", "--quiet")
        ]
        if not names or any(a.startswith("-") for a in names):
            return "block", "git branch -D (unparseable arguments)"
        return "cleanup-branch", names
    if subcommand == "checkout":
        if (
            "--force" in args
            or "." in args
            or any(is_short_force_cluster(a) for a in args)
        ):
            return "block", "git checkout --force or checkout ."
        return "safe", None
    if subcommand == "switch":
        if "-C" in args or "--force-create" in args:
            return "block", "git switch --force-create"
        if (
            "--discard-changes" in args
            or "--force" in args
            or any(is_short_force_cluster(a) for a in args)
        ):
            return "block", "git switch --discard-changes"
        return "safe", None
    if subcommand == "restore":
        options = args[: args.index("--")] if "--" in args else args
        # Only the standard index-only unstage, without alternate sources or modes.
        if options and options[0] in ("-S", "--staged") and options[1:] in ([], ["."]):
            return "safe", None
        if "." in args:
            return "block", "git restore . (or --source ... .)"
        return "safe", None
    if subcommand == "worktree":
        if args[:1] != ["remove"]:
            return "safe", None
        sub_args = [a for a in args[1:] if not re.fullmatch(r"\d*[<>]{1,2}[^<>]+", a)]
        forces = [a for a in sub_args if a in ("-f", "--force")]
        paths = [a for a in sub_args if a not in ("-f", "--force")]
        if not forces:
            if len(paths) == 1 and not paths[0].startswith("-"):
                return "cleanup-worktree", paths[0]
            return "block", "git worktree remove (unparseable arguments)"
        # One force only: a second one overrides a worktree lock, and a
        # lock means someone asked for the worktree to stay.
        if len(forces) != 1 or len(paths) != 1 or paths[0].startswith("-"):
            return "block", "git worktree remove --force (unparseable arguments)"
        return "cleanup-worktree", paths[0]
    if subcommand == "push":
        if any(
            a == "--force"
            or a.startswith("--force-with-lease")
            or a == "--mirror"
            or is_short_force_cluster(a)
            for a in args
        ):
            return "block", "git push --force"
        if any(a.startswith("+") for a in args):
            return "block", "git push +refspec"
        return "safe", None
    return "safe", None


# A shared budget bounds a sequence of Git/gh checks, not just each process.
VERIFY_DEADLINE = time.monotonic() + 5


class VerificationTimeout(Exception):
    pass


def verification_timeout(limit: float = 5) -> float:
    remaining = VERIFY_DEADLINE - time.monotonic()
    if remaining <= 0:
        raise VerificationTimeout("git verification timed out")
    return min(limit, remaining)


def run_git(directory: str, *args: str) -> subprocess.CompletedProcess[str]:
    try:
        return subprocess.run(
            ["git", "-C", directory, *args],
            capture_output=True,
            text=True,
            check=False,
            timeout=verification_timeout(),
        )
    except subprocess.TimeoutExpired as exc:
        raise VerificationTimeout("git verification timed out") from exc


def remote_default_branch(directory: str) -> str | None:
    remotes = run_git(directory, "remote").stdout.splitlines()
    remotes.sort(key=lambda remote: (remote != "origin", remote))
    for remote in remotes:
        result = run_git(directory, "symbolic-ref", "-q", f"refs/remotes/{remote}/HEAD")
        if result.returncode == 0:
            return result.stdout.strip()
    names = ("main", "master", "trunk", "develop", "dev")
    candidates = [
        f"refs/remotes/{remote}/{name}" for remote in remotes for name in names
    ]
    candidates.extend(f"refs/heads/{name}" for name in names)
    for ref in candidates:
        if run_git(directory, "rev-parse", "--verify", "-q", ref).returncode == 0:
            return ref
    return None


def base_remote_and_name(directory: str, base: str) -> tuple[str, str]:
    for remote in run_git(directory, "remote").stdout.splitlines():
        prefix = f"refs/remotes/{remote}/"
        if base.startswith(prefix):
            return remote, base.removeprefix(prefix)
    return "origin", base.removeprefix("refs/heads/")


def commit_is_merged(directory: str, rev: str) -> bool:
    """Prove ancestry, a matching merged PR, or an equivalent squash patch."""
    base = remote_default_branch(directory)
    if base is None:
        return False
    if run_git(directory, "merge-base", "--is-ancestor", rev, base).returncode == 0:
        return True
    branch = (
        run_git(directory, "symbolic-ref", "--quiet", "--short", rev)
        if rev == "HEAD"
        else None
    )
    if rev == "HEAD" and (branch is None or branch.returncode != 0):
        # A detached HEAD has no branch identity to look up in a pull request.
        name = None
    elif branch is not None:
        name = branch.stdout.strip()
    else:
        name = rev.removeprefix("refs/heads/")
    if name is not None:
        proof = merged_pr_proof(directory, name, rev, base)
        if proof is not None:
            return proof
    merge_base = run_git(directory, "merge-base", base, rev)
    if merge_base.returncode != 0:
        return False
    probe = run_git(
        directory,
        "-c",
        "user.name=cleanup",
        "-c",
        "user.email=cleanup@localhost",
        "commit-tree",
        f"{rev}^{{tree}}",
        "-p",
        merge_base.stdout.strip(),
        "-m",
        "guardrails-squash-probe",
    )
    if probe.returncode != 0:
        return False
    cherry = run_git(directory, "cherry", base, probe.stdout.strip())
    if cherry.returncode != 0 or not cherry.stdout:
        return False
    return cherry.stdout.splitlines()[0].startswith("-")


def branch_checked_out_elsewhere(
    porcelain: str, branch: str, removed_worktrees: set[str]
) -> bool:
    """True if `branch` is checked out in a worktree this same command has
    not already been verified to remove (`worktree remove --force ...`
    earlier in the same command frees the branch up for a later delete,
    exactly like running the two commands one after another would)."""
    marker = f"branch refs/heads/{branch}"
    for block in porcelain.split("\n\n"):
        lines = block.splitlines()
        if marker not in lines:
            continue
        path_line = next(
            (
                line[len("worktree ") :]
                for line in lines
                if line.startswith("worktree ")
            ),
            None,
        )
        if path_line is not None and os.path.realpath(path_line) in removed_worktrees:
            continue
        return True
    return False


def merged_pr_proof(directory: str, branch: str, rev: str, base: str) -> bool | None:
    remote_name, base_name = base_remote_and_name(directory, base)
    remote = run_git(directory, "remote", "get-url", remote_name)
    if remote.returncode != 0:
        return None
    try:
        result = subprocess.run(
            [
                "gh",
                "pr",
                "view",
                branch,
                "--repo",
                remote.stdout.strip(),
                "--json",
                "state,headRefOid,baseRefName,mergeCommit",
            ],
            cwd=directory,
            capture_output=True,
            text=True,
            check=False,
            timeout=verification_timeout(3),
        )
        if result.returncode != 0:
            return None
        info = json.loads(result.stdout)
        head = info.get("headRefOid", "")
        merged = (info.get("mergeCommit") or {}).get("oid", "")
        if not (
            info.get("state") == "MERGED"
            and info.get("baseRefName") == base_name
            and bool(re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", merged))
            and run_git(
                directory, "merge-base", "--is-ancestor", merged, base
            ).returncode
            == 0
        ):
            return None
        # A matching merged PR with missing head or newer local commits is
        # not repaired by a coincidentally equivalent net patch.
        return (
            isinstance(head, str)
            and bool(re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", head))
            and run_git(directory, "merge-base", "--is-ancestor", rev, head).returncode
            == 0
        )
    except (OSError, subprocess.TimeoutExpired, ValueError, AttributeError, TypeError):
        return None


def tip_is_approved(directory: str, rev: str, approved_tip: str | None) -> bool:
    if approved_tip is None:
        return False
    actual = run_git(directory, "rev-parse", "--verify", rev)
    return actual.returncode == 0 and actual.stdout.strip() == approved_tip


def protected_branch(directory: str, branch: str) -> bool:
    base = remote_default_branch(directory)
    return branch in PROTECTED_BRANCHES or (
        base is not None and branch == base_remote_and_name(directory, base)[1]
    )


def branch_is_removable(
    directory: str, branch: str, removed_worktrees: set[str]
) -> bool:
    """Structural rails only: the branch exists, is not protected, and no
    other worktree still has it checked out."""
    if protected_branch(directory, branch):
        return False
    exists = run_git(directory, "rev-parse", "--verify", "-q", f"refs/heads/{branch}")
    if exists.returncode != 0:
        return False
    worktrees = run_git(directory, "worktree", "list", "--porcelain")
    if worktrees.returncode != 0:
        return False
    return not branch_checked_out_elsewhere(worktrees.stdout, branch, removed_worktrees)


def branch_is_merged(
    directory: str,
    branch: str,
    removed_worktrees: set[str],
    approved_tip: str | None = None,
) -> bool:
    return branch_is_removable(directory, branch, removed_worktrees) and (
        tip_is_approved(directory, f"refs/heads/{branch}", approved_tip)
        or commit_is_merged(directory, f"refs/heads/{branch}")
    )


def worktree_candidate(directory: str, path: str) -> tuple[str, str | None] | None:
    """(resolved path, branch) for a worktree that may be removed: it exists,
    is not the current or main worktree, is unlocked, and is not on a
    protected branch. None otherwise."""
    full = path if os.path.isabs(path) else os.path.join(directory, path)
    resolved = os.path.realpath(full)
    worktrees = run_git(directory, "worktree", "list", "--porcelain")
    blocks = worktrees.stdout.strip().split("\n\n")
    if worktrees.returncode != 0 or not blocks:
        return None
    if not os.path.isdir(full) and not os.path.isabs(path):
        matches = [
            line[9:]
            for line in worktrees.stdout.splitlines()
            if line.startswith("worktree ") and line[9:].endswith("/" + path)
        ]
        if len(matches) == 1:
            full = matches[0]
            resolved = os.path.realpath(full)
    if not os.path.isdir(full):
        return None
    # Never remove the main/current worktree, a foreign repo, or a locked entry.
    current = run_git(directory, "rev-parse", "--show-toplevel")
    if current.returncode != 0:
        return None
    if resolved in (
        os.path.realpath(current.stdout.strip()),
        os.path.realpath(blocks[0].splitlines()[0].removeprefix("worktree ")),
    ):
        return None
    entry = next(
        (
            b
            for b in blocks
            if any(
                line.startswith("worktree ") and os.path.realpath(line[9:]) == resolved
                for line in b.splitlines()
            )
        ),
        None,
    )
    if entry is None or any(line.startswith("locked") for line in entry.splitlines()):
        return None
    branch = next(
        (
            line.removeprefix("branch refs/heads/")
            for line in entry.splitlines()
            if line.startswith("branch ")
        ),
        None,
    )
    # A detached worktree has no branch to protect; its HEAD still has to be
    # merged into the base or match the approved tip.
    if branch is not None and protected_branch(directory, branch):
        return None
    return resolved, branch


def worktree_is_merged(
    directory: str, path: str, approved_tip: str | None = None
) -> str | None:
    """Returns the worktree's realpath when it is safe to remove (merged,
    no uncommitted files unless explicitly approved), so the caller can treat it as gone
    for a later `branch -D` in the same command. None otherwise."""
    candidate = worktree_candidate(directory, path)
    if candidate is None:
        return None
    resolved, _branch = candidate
    approved = tip_is_approved(resolved, "HEAD", approved_tip)
    status = run_git(
        resolved, "status", "--porcelain", "--untracked-files=all", "--ignored"
    )
    if status.returncode != 0 or (status.stdout.strip() and not approved):
        return None
    if not approved and not commit_is_merged(resolved, "HEAD"):
        return None
    return resolved


def worktree_is_removable(directory: str, path: str) -> str | None:
    """Relaxed policy: only structural rails apply, not merge proof or dirt."""
    candidate = worktree_candidate(directory, path)
    return None if candidate is None else candidate[0]


# hook-config.json's block_patterns predate this rewrite and are documented
# and tested with bash/POSIX ERE syntax (e.g. "git[[:space:]]+status"),
# which Python's `re` does not understand natively. Translate the common
# POSIX bracket classes so existing configs keep working unchanged.
POSIX_CLASSES = {
    "[:alpha:]": r"a-zA-Z",
    "[:digit:]": r"0-9",
    "[:alnum:]": r"a-zA-Z0-9",
    "[:space:]": r"\s",
    "[:upper:]": r"A-Z",
    "[:lower:]": r"a-z",
    "[:blank:]": r" \t",
    "[:punct:]": r"!-/:-@\[-`{-~",
    "[:xdigit:]": r"0-9A-Fa-f",
    "[:cntrl:]": r"\x00-\x1f\x7f",
    "[:print:]": r"\x20-\x7e",
    "[:graph:]": r"\x21-\x7e",
}


def translate_posix_classes(pattern: str) -> str:
    for posix, replacement in POSIX_CLASSES.items():
        pattern = pattern.replace(posix, replacement)
    return pattern


def load_patterns(raw: str) -> list[tuple[re.Pattern[str], str]]:
    """Returns (compiled, original_text) pairs so a match can still show
    the user's own config text rather than its POSIX-class translation."""
    patterns = []
    for line in raw.splitlines():
        line = line.strip()
        if not line:
            continue
        try:
            patterns.append((re.compile(translate_posix_classes(line)), line))
        except re.error:
            print(
                f"git-guardrails: skipping invalid block pattern: {line}",
                file=sys.stderr,
            )
    return patterns


def project_policy(directory: str, projects: dict) -> dict:
    if not projects:
        return {}
    result = run_git(directory, "rev-parse", "--show-toplevel")
    if result.returncode != 0:
        return {}
    entry = projects.get(os.path.realpath(result.stdout.rstrip("\n")))
    if not isinstance(entry, dict):
        return {}
    policy = entry.get("gitGuardrails")
    return policy if isinstance(policy, dict) else {}


def evaluate_git_call(
    git_tokens: list[str],
    ctx: Ctx,
    patterns: list[tuple[re.Pattern[str], str]],
    allow_force_push: bool,
    cleanup_policy: str,
    blocks: list[tuple[str, bool]],
    removed_worktrees: set[str],
) -> None:
    """git_tokens[0] == "git"; the rest runs to the end of its statement."""
    directory, trusted, remaining, approved_tip = parse_global_opts(git_tokens, ctx.cwd)
    overall_trusted = ctx.trusted and trusted
    if not remaining:
        return
    subcommand, args = remaining[0], remaining[1:]

    project = project_policy(directory, ctx.projects) if ctx.trusted else {}
    if isinstance(project.get("allowForcePush"), bool):
        allow_force_push = project["allowForcePush"]
    if project.get("cleanupPolicy") in ("strict", "relaxed"):
        cleanup_policy = project["cleanupPolicy"]
    project_patterns = project.get("blockPatterns")
    if isinstance(project_patterns, list):
        patterns = patterns + load_patterns(
            "\n".join(line for line in project_patterns if isinstance(line, str))
        )
    statement_text = "git " + " ".join(remaining)
    for compiled, original in patterns:
        if compiled.search(statement_text):
            blocks.append((original, subcommand in CLEANUP_SUBCOMMANDS))

    if subcommand == "push" and allow_force_push:
        return

    kind, info = classify(subcommand, normalize_guarded_options(subcommand, args))
    is_cleanup_subcommand = subcommand in CLEANUP_SUBCOMMANDS
    if kind == "safe":
        return
    if kind == "block":
        blocks.append((str(info), is_cleanup_subcommand))
        return
    if kind == "cleanup-branch":
        names = info if isinstance(info, list) else []
        if cleanup_policy != "relaxed" and approved_tip is not None and len(names) != 1:
            blocks.append(("cleanup approval requires exactly one branch", True))
            return
        if overall_trusted and names:
            if cleanup_policy == "relaxed":
                removable = all(
                    branch_is_removable(directory, name, removed_worktrees)
                    for name in names
                )
            else:
                removable = all(
                    branch_is_merged(directory, name, removed_worktrees, approved_tip)
                    for name in names
                )
            if removable:
                return
        blocks.append((f"git branch -D {' '.join(names)}", True))
        return
    if kind == "cleanup-worktree":
        path = str(info)
        if not overall_trusted:
            resolved = None
        elif cleanup_policy == "relaxed":
            resolved = worktree_is_removable(directory, path)
        else:
            resolved = worktree_is_merged(directory, path, approved_tip)
        if resolved is not None:
            removed_worktrees.add(resolved)
            return
        full = path if os.path.isabs(path) else os.path.join(directory, path)
        worktrees = run_git(directory, "worktree", "list", "--porcelain")
        suffix_match = any(
            line.startswith("worktree ") and line[9:].endswith("/" + path)
            for line in worktrees.stdout.splitlines()
        )
        if (
            overall_trusted
            and not any(c in path for c in "$*?[]`")
            and not any(a in ("-f", "--force") for a in args)
            and not os.path.exists(full)
            and not suffix_match
        ):
            return  # Native git reports the missing target; no files can be lost.
        blocks.append(
            (
                f"git worktree remove {path} (cleanup safety not verified)",
                True,
            )
        )
        return


SUBST_OPENER = re.compile(r"^.*(?:\$\(|`|<\(|>\()")


def trim_grouping_chars(span: list[str]) -> list[str]:
    """Drops a leading "("/"{" glued to the first token and a trailing
    ")"/"}" glued to the last, e.g. `(git reset --hard)` after splitting
    on separators is `["(git", "reset", "--hard)"]` - shlex has no notion
    of shell grouping, so these punctuation chars stay stuck to words."""
    span = list(span)
    if span and span[0][:1] in ("(", "{"):
        span[0] = span[0][1:]
    if span and span[-1][-1:] in (")", "}", "`"):
        span[-1] = span[-1][:-1]
    return span


def walk(
    tokens: list[str],
    ctx: Ctx,
    patterns: list[tuple[re.Pattern[str], str]],
    allow_force_push: bool,
    cleanup_policy: str,
    depth: int,
    blocks: list[tuple[str, bool]],
    removed_worktrees: set[str],
) -> None:
    for raw_span in split_statements(tokens):
        span = trim_grouping_chars(raw_span)
        if not span:
            continue

        # cd/pushd/popd only matters as the statement's own command, behind
        # at most the known wrapper keywords - an unrecognized wrapper
        # (e.g. `nice cd x`) just leaves cwd untracked, which only makes
        # later verification more conservative, never less safe.
        i = 0
        while i < len(span) and (
            span[i] in STRIP_PREFIXES or VAR_ASSIGNMENT.match(span[i])
        ):
            i += 1
        head_rest = span[i:]
        head_base = head_rest[0].rsplit("/", 1)[-1] if head_rest else ""
        if head_base in ("cd", "pushd", "popd"):
            handle_cd(head_base, head_rest, ctx)
            continue

        # A git invocation is detected by scanning every token position, not
        # only recognized command-start positions: any wrapper this parser
        # doesn't know (nice, timeout N, strace, ...) must not be able to
        # hide git from evaluation. `eval` and `bash|sh|zsh|dash -c` are the
        # two places a *quoted* command reaches this parser as one token
        # instead of separate words, so their argument gets tokenized too -
        # ordinary quoted arguments (a commit message, a heredoc body) do
        # not, so they stay allowed.
        for j, token in enumerate(span):
            # `$(git`, `` `git ``, `<(git`, and `X=$(git` are one shlex token;
            # command substitution still runs git, so look past the opener.
            base = SUBST_OPENER.sub("", token).rsplit("/", 1)[-1]
            # ANSI-C and locale quoting (`$'git'`, `$"git"`) shlex-tokenize to
            # a bare `$git` - no `$(` for SUBST_OPENER to strip - but bash
            # expands both to the plain word `git` and runs it for real. A
            # leading `$` left over any other way (a literal `$git` variable
            # reference) is conservatively treated the same: blocking a
            # dereferenced variable that happens to spell out a command name
            # is an acceptable false positive for a fail-closed guard.
            base = base[1:] if base.startswith("$") else base
            # Case-insensitive: `GIT`, `/usr/bin/GIT`, and `./GIT` all run the
            # real git binary on macOS's case-insensitive filesystem. `eval`
            # is a shell builtin (resolved by bash's own keyword table, never
            # the filesystem), so it stays case-sensitive on purpose.
            if base.lower() == "git":
                evaluate_git_call(
                    span[j:],
                    ctx,
                    patterns,
                    allow_force_push,
                    cleanup_policy,
                    blocks,
                    removed_worktrees,
                )
                break
            if depth == 0 and base == "eval":
                nested = " ".join(span[j + 1 :])
                if nested:
                    inner = tokenize(strip_heredocs(nested))
                    walk(
                        inner,
                        ctx.copy(),
                        patterns,
                        allow_force_push,
                        cleanup_policy,
                        depth + 1,
                        blocks,
                        removed_worktrees,
                    )
                break
            if depth == 0 and base.lower() in INTERPRETERS:
                script = shell_dash_c_script(span, j)
                if script is not None:
                    inner = tokenize(strip_heredocs(script))
                    walk(
                        inner,
                        ctx.copy(),
                        patterns,
                        allow_force_push,
                        cleanup_policy,
                        depth + 1,
                        blocks,
                        removed_worktrees,
                    )
                    break


def decide(
    command: str,
    cwd: str,
    allow_force_push: bool,
    patterns: list[tuple[re.Pattern[str], str]],
    cleanup_policy: str = "strict",
    projects: dict | None = None,
) -> tuple[str, bool] | None:
    global VERIFY_DEADLINE
    VERIFY_DEADLINE = time.monotonic() + 5
    tokens = tokenize(strip_heredocs(command))
    ctx = Ctx(cwd, True, projects)
    blocks: list[tuple[str, bool]] = []
    walk(tokens, ctx, patterns, allow_force_push, cleanup_policy, 0, blocks, set())
    return blocks[0] if blocks else None


def main() -> None:
    command = os.environ.get("GG_COMMAND", "")
    cwd = os.environ.get("GG_CWD") or os.getcwd()
    allow_force_push = os.environ.get("GG_ALLOW_FORCE_PUSH") == "1"
    cleanup_policy = os.environ.get("GG_CLEANUP_POLICY", "strict")
    if cleanup_policy not in CLEANUP_POLICIES:
        cleanup_policy = "strict"
    patterns = load_patterns(os.environ.get("GG_PATTERNS", ""))

    try:
        projects = json.loads(os.environ.get("GG_PROJECTS") or "{}")
        result = decide(
            command,
            cwd,
            allow_force_push,
            patterns,
            cleanup_policy,
            projects if isinstance(projects, dict) else None,
        )
    except ParseError:
        result = ("could not safely parse this command (failing closed)", False)
    except VerificationTimeout:
        result = ("git verification timed out (failing closed)", False)

    if result is None:
        print("ALLOW")
        return
    rule, cleanup_hint = result
    print("BLOCK")
    print(rule)
    print("1" if cleanup_hint else "0")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001 - fail closed on any bug, never silently allow
        print("BLOCK")
        print(f"internal error while analyzing this command: {exc}")
        print("0")
