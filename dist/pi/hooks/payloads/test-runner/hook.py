#!/usr/bin/env python3
"""Stop hook: focused test execution at agent-finish time.

Runs tests causally related to edited files. Never runs a full project test
suite unless TEST_RUNNER_FULL=1 is set explicitly. Python and Go tests run from
their nearest project manifest directory, bounded by the hook cwd. Automatic
feedback is advisory: the hook always exits 0, and explicit test commands and
CI remain strict.

Input: JSON on stdin (or HOOK_INPUT_JSON). Output: diagnostics on stderr; on Pi
Stop envelopes, {"decision":"allow"} on stdout.
"""

from __future__ import annotations

import contextlib
import fnmatch
import hashlib
import json
import os
import re
import select
import shutil
import signal
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

START = time.monotonic()


@contextlib.contextmanager
def scoped_env(name: str, value: str):
    """Set an environment variable for child processes started inside the block."""
    previous = os.environ.get(name)
    os.environ[name] = value
    try:
        yield
    finally:
        if previous is None:
            os.environ.pop(name, None)
        else:
            os.environ[name] = previous


def logical_cwd() -> str:
    """Return $PWD when it names the current directory, as a shell would."""
    pwd = os.environ.get("PWD", "")
    try:
        if os.path.isabs(pwd) and os.path.samefile(pwd, "."):
            return pwd
    except OSError:
        pass
    return os.getcwd()


def chdir(path: str) -> None:
    """Change directory and keep $PWD logical for child processes, like `cd`.

    Without this, children inherit the parent's $PWD, and a shell child falls
    back to the physical path when the directory sits behind a symlink.
    """
    target = os.path.normpath(os.path.join(logical_cwd(), path))
    os.chdir(path)
    os.environ["PWD"] = target


RED = "\033[0;31m"
GREEN = "\033[0;32m"
YELLOW = "\033[0;33m"
BLUE = "\033[0;34m"
CYAN = "\033[0;36m"
NC = "\033[0m"

STATE_NAMESPACE = "cc-thingz/hooks-v2"
COMPACT_LINES = 120
COMPACT_BYTES = 8000
OUTPUT_LIMIT_BYTES = 1048576
REPORT_LIMIT_BYTES = 8 * 1024 * 1024
KILL_GRACE_SECS = 2.0
DEFAULT_TIMEOUT_SECS = 90
MAX_TIMEOUT_SECS = 110
PYTEST_ARGS = ["-q", "--maxfail=1", "--tb=short"]
TEST_TARGETS = ("test", "tests", "check", "verify")
MANIFEST_NAMES = (
    "pyproject.toml",
    "uv.lock",
    "package.json",
    "go.mod",
    "go.sum",
    "go.work",
    "go.work.sum",
    "bun.lock",
    "bun.lockb",
    "yarn.lock",
    "package-lock.json",
    "pnpm-lock.yaml",
    "pnpm-workspace.yaml",
)
EXCLUDED_PARTS = (
    "node_modules/",
    "vendor/",
    "venv/",
    ".venv/",
    "env/",
    "virtualenv/",
    "dist/",
    "build/",
    "target/",
    ".tox/",
    ".eggs/",
    "__pycache__/",
    ".pytest_cache/",
    ".mypy_cache/",
    ".cargo/",
    ".next/",
    ".nuxt/",
    "coverage/",
)
CODE_SUFFIXES = (
    ".py", ".go", ".rs", ".cs", ".csproj", ".sln", ".props", ".targets", ".java",
    ".kt", ".kts", ".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts",
    ".sh", ".bash", ".bats",
)  # fmt: skip
CODE_NAMES = frozenset(
    {
        "Cargo.toml",
        "Cargo.lock",
        "rust-toolchain",
        "rust-toolchain.toml",
        "pom.xml",
        "build.gradle",
        "settings.gradle",
        "gradle.properties",
    }
)
JS_EXTENSIONS = (".js", ".jsx", ".ts", ".tsx", ".mjs", ".cjs", ".mts", ".cts")
JS_TEST_NAME = re.compile(
    r"(?:.*\.(?:test|spec)|test_.*|.*_test)\.(?:js|jsx|ts|tsx|mjs|cjs|mts|cts)$"
)
JS_TEST_CALL = re.compile(
    r"(^|[^A-Za-z0-9_$])(describe|it|test|suite)"
    r"([ \t\f\v\r]*\.[ \t\f\v\r]*[A-Za-z_$][A-Za-z0-9_$]*)*[ \t\f\v\r]*\(",
    re.MULTILINE,
)
CSHARP_TEST_PROJECT = re.compile(
    r"<IsTestProject>[ \t]*true[ \t]*</IsTestProject>"
    r"|Microsoft\.NET\.Test\.Sdk|xunit|nunit|MSTest\.TestFramework",
    re.IGNORECASE,
)
JVM_TEST_SUFFIXES = tuple(
    f"{kind}.{ext}"
    for kind in ("Test", "Tests", "Spec", "IT")
    for ext in ("java", "kt")
)
JVM_BUILD_FILES = frozenset(
    {
        "pom.xml",
        "build.gradle",
        "build.gradle.kts",
        "settings.gradle",
        "settings.gradle.kts",
        "gradle.properties",
    }
)
PRUNED_PYTHON_DIRS = frozenset(
    {".git", ".venv", "venv", "node_modules", "vendor", "dist", "build", ".tox"}
    | {"__pycache__"}
)


# --- Test report evidence -------------------------------------------------


def parse_report(kind: str, text: str) -> tuple[int, int, str]:
    """Read execution evidence from Go JSON, Jest/Vitest JSON, or Bun JUnit."""
    if kind == "go-json":
        executed = failed = 0
        completed = False
        output: list[str] = []
        for line in text.splitlines():
            try:
                event = json.loads(line)
            except ValueError:
                output.append(line + "\n")
                continue
            if not isinstance(event, dict):
                raise ValueError("invalid Go test event")
            action = event.get("Action")
            if action in {"pass", "fail", "skip"} and event.get("Package"):
                completed = True
            if (
                isinstance(event.get("Test"), str)
                and event["Test"]
                and action in {"pass", "fail"}
            ):
                executed += 1
                failed += action == "fail"
            if isinstance(event.get("Output"), str):
                output.append(event["Output"])
        if not completed:
            raise ValueError("Go report has no completed package")
        return executed, failed, "".join(output)
    if kind == "js-json":
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("invalid JS test report")
        passed, failed = data.get("numPassedTests"), data.get("numFailedTests")
        if any(type(value) is not int or value < 0 for value in (passed, failed)):
            raise ValueError("JS report lacks valid test execution counts")
        diagnostics: list[str] = []
        for suite in data.get("testResults", []):
            if not isinstance(suite, dict):
                continue
            if isinstance(suite.get("message"), str) and suite["message"]:
                diagnostics.append(suite["message"])
            for test in suite.get("assertionResults", []):
                if isinstance(test, dict):
                    diagnostics.extend(
                        message
                        for message in test.get("failureMessages", [])
                        if isinstance(message, str)
                    )
        return passed + failed, failed, "\n".join(diagnostics)
    if kind == "bun-junit":
        root = ET.fromstring(text)
        executed = failed = 0
        diagnostics = []
        for test in root.iter("testcase"):
            if test.find("skipped") is not None:
                continue
            executed += 1
            errors = [*test.findall("failure"), *test.findall("error")]
            failed += bool(errors)
            for error in errors:
                diagnostics.append(error.text or error.get("message", "Test failed"))
        return executed, failed, "\n".join(diagnostics)
    raise ValueError(f"unknown report kind: {kind}")


def read_report(kind: str, path: str, captured: str) -> tuple[int, int, str]:
    """Parse the report file at path, or the captured output when path is empty."""
    try:
        if path:
            with Path(path).open("rb") as stream:
                raw = stream.read(REPORT_LIMIT_BYTES + 1)
        else:
            raw = captured.encode()
        if len(raw) > REPORT_LIMIT_BYTES:
            raise ValueError("test report exceeds 8 MiB")
        return parse_report(kind, raw.decode())
    except Exception as error:
        raise ValueError(f"Test report unavailable: {error}") from error


# --- Pure helpers ---------------------------------------------------------


def compact_output(text: str) -> str:
    """Drop blank lines and cap the result by line count and bytes."""
    used = count = 0
    truncated = False
    kept: list[bytes] = []
    for line in text.encode(errors="replace").split(b"\n"):
        if not line.strip():
            continue
        count += 1
        if count > COMPACT_LINES or used >= COMPACT_BYTES:
            truncated = True
            continue
        if len(line) > COMPACT_BYTES - used:
            line = line[: COMPACT_BYTES - used]
            truncated = True
        kept.append(line)
        used += len(line) + 1
    lines = [line.decode(errors="replace") for line in kept]
    if truncated:
        lines.append("... output truncated ...")
    return "\n".join(lines)


def normalize_timeout(value: str | None) -> int:
    if value is None or not re.fullmatch(r"[0-9]+", value):
        return DEFAULT_TIMEOUT_SECS
    return max(1, min(MAX_TIMEOUT_SECS, int(value)))


def parse_metadata(raw: str) -> tuple[bool, str, str]:
    """Return (is_pi_stop_envelope, cwd, session_id); raise on invalid input."""
    data = json.loads(raw if raw.strip() else "{}")
    if not isinstance(data, dict):
        raise ValueError("input is not an object")
    stop = data.get("event") == "stop"
    pi = stop and isinstance(data.get("piEvent"), dict)
    if stop and "piEvent" in data and not pi:
        raise ValueError("invalid piEvent")
    source = data["piEvent"] if pi else data
    vendor = data["vendorEvent"] if isinstance(data.get("vendorEvent"), dict) else {}

    def field(name: str):
        value = source.get(name)
        return vendor.get(name) if value is None else value

    cwd = field("cwd")
    if cwd is not None and (
        not isinstance(cwd, str) or "\x00" in cwd or (cwd and not os.path.isdir(cwd))
    ):
        raise ValueError("invalid cwd")
    session = field("session_id")
    session = str(session) if session is not None else "default"
    return bool(pi), cwd or "", session.replace("\x00", "_") or "default"


def safe_session_id(session: str) -> str:
    allowed = set(b"ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789_.-")
    return (
        "".join(chr(b) if b in allowed else "_" for b in session.encode()) or "default"
    )


def path_is_excluded(path: str) -> bool:
    return any(part in path for part in EXCLUDED_PARTS)


def has_code_extension(path: str) -> bool:
    return path.endswith(CODE_SUFFIXES) or path in CODE_NAMES


def dirname(path: str) -> str:
    return os.path.dirname(path) or "."


def nearest_project_root(path: str, manifest: str) -> str:
    """Inputs are hook-relative paths. Never inherit a project above the hook cwd."""
    directory = dirname(path)
    while directory not in (".", "/"):
        if os.path.isfile(f"{directory}/{manifest}"):
            return directory
        directory = dirname(directory)
    return "."


def makefile_has_target(makefile: str, target: str) -> bool:
    try:
        text = Path(makefile).read_text(errors="replace")
    except OSError:
        return False
    return bool(re.search(rf"^[ \t\f\v\r]*{target}[ \t\f\v\r]*:", text, re.MULTILINE))


def makefile_target(makefile: str) -> str | None:
    return next((t for t in TEST_TARGETS if makefile_has_target(makefile, t)), None)


def nearest_non_root_makefile(path: str) -> str | None:
    directory = dirname(path)
    while directory not in (".", "/"):
        if os.path.isfile(f"{directory}/Makefile"):
            return f"{directory}/Makefile"
        directory = dirname(directory)
    return None


def find_paths(
    base: str,
    *,
    maxdepth: int | None = None,
    prune=None,
    match=None,
    dirs: bool = False,
) -> list[str]:
    """Walk base like find(1): paths keep the base prefix, symlinks are not followed.

    prune(path, name) skips a directory subtree without evaluating match on it.
    Regular files are matched by name; with dirs=True directories are too.
    """
    found: list[str] = []

    def walk(directory: str, depth: int) -> None:
        try:
            entries = sorted(os.scandir(directory), key=lambda entry: entry.name)
        except OSError:
            return
        for entry in entries:
            path = f"{directory}/{entry.name}"
            is_dir = entry.is_dir(follow_symlinks=False)
            if is_dir and prune is not None and prune(path, entry.name):
                continue
            is_file = entry.is_file(follow_symlinks=False)
            if (is_file or (dirs and is_dir)) and (match is None or match(entry.name)):
                found.append(path)
            if is_dir and (maxdepth is None or depth < maxdepth):
                walk(path, depth + 1)

    walk(base, 1)
    return found


def has_package_json(path: str, _name: str = "") -> bool:
    return os.path.isfile(f"{path}/package.json")


def is_js_test_file(path: str) -> bool:
    if JS_TEST_NAME.match(os.path.basename(path)):
        return True
    return any(
        part in path for part in ("/__tests__/", "/tests/", "/test/")
    ) or path.startswith(("tests/", "test/"))


def js_file_has_tests(path: str) -> bool:
    try:
        return bool(JS_TEST_CALL.search(Path(path).read_text(errors="ignore")))
    except OSError:
        return False


def first_sorted_file(directory: str, pattern: str) -> str | None:
    try:
        names = sorted(os.listdir(directory))
    except OSError:
        return None
    for name in names:
        if fnmatch.fnmatchcase(name, pattern) and os.path.isfile(f"{directory}/{name}"):
            return f"{directory}/{name}".removeprefix("./")
    return None


def csharp_is_test_project(project: str) -> bool:
    if fnmatch.fnmatchcase(os.path.basename(project), "*Test*.csproj"):
        return True
    try:
        return bool(
            CSHARP_TEST_PROJECT.search(Path(project).read_text(errors="replace"))
        )
    except OSError:
        return False


def walk_up(path: str):
    """Yield dirname(path) and each ancestor up to and including '.'."""
    directory = dirname(path)
    while directory and directory != "/":
        yield directory
        if directory == ".":
            return
        directory = dirname(directory)


def csharp_containing_solution(path: str) -> str | None:
    if path.endswith(".sln") and os.path.isfile(path):
        return path
    for directory in walk_up(path):
        found = first_sorted_file(directory, "*.sln")
        if found:
            return found
    return first_sorted_file(".", "*.sln")


def csharp_nearest_csproj(path: str) -> str | None:
    if path.endswith(".csproj") and os.path.isfile(path):
        return path
    for directory in walk_up(path):
        found = first_sorted_file(directory, "*.csproj")
        if found:
            return found
    return first_sorted_file(".", "*.csproj")


def csharp_nearest_test_csproj(path: str) -> str | None:
    if path.endswith(".csproj") and csharp_is_test_project(path):
        return path
    for directory in walk_up(path):
        try:
            names = sorted(os.listdir(directory))
        except OSError:
            continue
        for name in names:
            candidate = f"{directory}/{name}"
            if (
                fnmatch.fnmatchcase(name, "*.csproj")
                and os.path.isfile(candidate)
                and csharp_is_test_project(candidate)
            ):
                return candidate.removeprefix("./")
    return None


def csharp_test_target(path: str) -> str | None:
    if path.endswith(".sln"):
        return path if os.path.isfile(path) else None
    if path.endswith(".csproj"):
        if csharp_is_test_project(path):
            return path
        return (
            csharp_nearest_test_csproj(path) or csharp_containing_solution(path) or path
        )
    if path.endswith((".cs", ".props", ".targets")):
        return (
            csharp_nearest_test_csproj(path)
            or csharp_containing_solution(path)
            or csharp_nearest_csproj(path)
        )
    return None


def csharp_full_test_target() -> str | None:
    found = sorted(find_paths(".", maxdepth=4, match=lambda n: n.endswith(".sln")))
    if found:
        return found[0].removeprefix("./")
    projects = sorted(
        find_paths(".", maxdepth=5, match=lambda n: n.endswith(".csproj"))
    )
    for project in projects:
        if csharp_is_test_project(project):
            return project.removeprefix("./")
    return projects[0].removeprefix("./") if projects else None


def jvm_has_gradle_settings(directory: str) -> bool:
    return (
        os.path.isfile(f"{directory}/settings.gradle")
        or os.path.isfile(f"{directory}/settings.gradle.kts")
        or os.access(f"{directory}/gradlew", os.X_OK)
        and os.path.isfile(f"{directory}/gradlew")
    )


def jvm_has_build_file(directory: str) -> bool:
    return os.path.isfile(f"{directory}/build.gradle") or os.path.isfile(
        f"{directory}/build.gradle.kts"
    )


def jvm_nearest_gradle_root(path: str) -> str | None:
    build_candidate = None
    for directory in walk_up(path):
        if jvm_has_gradle_settings(directory):
            return directory
        if build_candidate is None and jvm_has_build_file(directory):
            build_candidate = directory
    return "." if jvm_has_gradle_settings(".") else build_candidate


def jvm_nearest_gradle_project_dir(root: str, path: str) -> str:
    directory = dirname(path)
    while directory and directory != "/":
        if jvm_has_build_file(directory):
            return directory
        if directory in (root, "."):
            break
        directory = dirname(directory)
    return root


def jvm_gradle_test_task(root: str, path: str) -> str:
    project_dir = jvm_nearest_gradle_project_dir(root, path)
    if project_dir in (root, "."):
        return "test"
    rel = project_dir.removeprefix("./")
    if root != ".":
        rel = rel.removeprefix(f"{root}/")
    return ":" + rel.replace("/", ":") + ":test"


def jvm_nearest_pom(path: str) -> str | None:
    if path == "pom.xml" and os.path.isfile(path):
        return path
    for directory in walk_up(path):
        if os.path.isfile(f"{directory}/pom.xml"):
            return f"{directory}/pom.xml"
    return "pom.xml" if os.path.isfile("pom.xml") else None


def jvm_test_filter(path: str) -> str | None:
    base = os.path.basename(path)
    return base.rsplit(".", 1)[0] if base.endswith(JVM_TEST_SUFFIXES) else None


def jvm_find_tests_for_source(base_dir: str, path: str) -> str | None:
    stem = os.path.basename(path).rsplit(".", 1)[0]
    if not os.path.isdir(base_dir):
        base_dir = "."
    names = {f"{stem}{suffix}" for suffix in JVM_TEST_SUFFIXES}
    found = find_paths(base_dir, maxdepth=8, match=lambda n: n in names)
    return jvm_test_filter(sorted(found)[0]) if found else None


def jvm_gradle_available(root: str) -> bool:
    return os.access(f"{root}/gradlew", os.X_OK) or shutil.which("gradle") is not None


def jvm_maven_available(pom: str) -> bool:
    wrapper = f"{dirname(pom)}/mvnw"
    return os.access(wrapper, os.X_OK) or shutil.which("mvn") is not None


def find_node_bin(name: str) -> str | None:
    directory = os.getcwd()
    while directory and directory != "/":
        candidate = f"{directory}/node_modules/.bin/{name}"
        if os.path.isfile(candidate) and os.access(candidate, os.X_OK):
            return candidate
        directory = os.path.dirname(directory)
    return None


def resolve_node_tool(name: str) -> str | None:
    return find_node_bin(name) or (name if shutil.which(name) else None)


def js_config_exists(prefix: str) -> bool:
    """A prefix.config.* file within three levels, excluding nested projects."""
    return bool(
        find_paths(
            ".",
            maxdepth=3,
            prune=has_package_json,
            match=lambda n: n.startswith(f"{prefix}.config."),
            dirs=True,
        )
    )


def js_test_files_in(directory: str, *, maxdepth: int | None, prune) -> list[str]:
    return find_paths(
        directory,
        maxdepth=maxdepth,
        prune=prune,
        match=lambda n: (
            ".test." in n or ".spec." in n or n.startswith("test_") and "." in n[5:]
        ),
    )


def find_js_tests_for_source(path: str, candidates: list[str]) -> list[str]:
    stem = os.path.basename(path).rsplit(".", 1)[0]
    directory = path.rsplit("/", 1)[0] if "/" in path else "."
    owner = nearest_project_root(path, "package.json")
    matched = []
    for candidate in candidates:
        if nearest_project_root(candidate, "package.json") != owner:
            continue
        relative = candidate if owner == "." else candidate.removeprefix(f"{owner}/")
        candidate_dir = candidate.rsplit("/", 1)[0] if "/" in candidate else candidate
        if not relative.startswith(("tests/", "test/", "src/")) and (
            candidate_dir != directory
        ):
            continue
        base = os.path.basename(candidate)
        if base.startswith((f"{stem}.test.", f"{stem}.spec.", f"test_{stem}.")):
            matched.append(candidate)
    return matched


def parse_light_toml(text: str) -> dict:
    """Minimal pyproject reader for interpreters without tomllib or tomli."""

    def strip_comment(line: str) -> str:
        result = []
        quote = ""
        escaped = False
        for char in line:
            if quote:
                result.append(char)
                if escaped:
                    escaped = False
                elif char == "\\":
                    escaped = True
                elif char == quote:
                    quote = ""
                continue
            if char in "'\"":
                quote = char
                result.append(char)
                continue
            if char == "#":
                break
            result.append(char)
        return "".join(result)

    data: dict = {
        "project": {"dependencies": [], "optional-dependencies": {}},
        "dependency-groups": {},
    }
    section = ""
    lines = text.splitlines()
    index = 0
    while index < len(lines):
        line = strip_comment(lines[index]).strip()
        index += 1
        if not line:
            continue
        match = re.match(r"\[([^\]]+)\]\s*$", line)
        if match:
            section = match.group(1).strip().strip("'\"")
            continue
        match = re.match(r"([A-Za-z0-9_.-]+|'[^']+'|\"[^\"]+\")\s*=\s*(.*)$", line)
        if not match:
            continue
        key = match.group(1).strip().strip("'\"")
        value = match.group(2)
        if "[" not in value:
            continue
        buffer = value
        depth = value.count("[") - value.count("]")
        while depth > 0 and index < len(lines):
            next_line = strip_comment(lines[index])
            index += 1
            buffer += "\n" + next_line
            depth += next_line.count("[") - next_line.count("]")
        deps = re.findall(r"['\"]([^'\"]+)['\"]", buffer)
        if section == "project" and key == "dependencies":
            data["project"]["dependencies"] = deps
        elif section == "project.optional-dependencies":
            data["project"]["optional-dependencies"][key] = deps
        elif section == "dependency-groups":
            data["dependency-groups"][key] = deps
    return data


def parse_toml(text: str) -> dict | None:
    try:
        import tomllib
    except ImportError:
        try:
            import tomli as tomllib
        except ImportError:
            return None
    try:
        return tomllib.loads(text)
    except Exception:
        return None


def contains_pytest(value) -> bool:
    if isinstance(value, str):
        name = re.split(r"[<>=!~; \\[]", value.strip(), maxsplit=1)[0]
        name = name.lower().replace("_", "-")
        return name == "pytest" or name.startswith("pytest-")
    if isinstance(value, list):
        return any(contains_pytest(item) for item in value)
    if isinstance(value, dict):
        return any(contains_pytest(item) for item in value.values())
    return False


def choose_name(names: list[str]) -> str:
    for preferred in ("test", "tests", "dev", "ci"):
        if preferred in names:
            return preferred
    return sorted(names)[0] if names else ""


def group_contains_pytest(
    groups: dict, name: str, seen: set[str] | None = None
) -> bool:
    seen = set() if seen is None else seen
    if name in seen:
        return False
    seen.add(name)
    deps = groups.get(name)
    if contains_pytest(deps):
        return True
    if isinstance(deps, list):
        for item in deps:
            included = item.get("include-group") if isinstance(item, dict) else None
            if isinstance(included, str) and group_contains_pytest(
                groups, included, seen
            ):
                return True
    return False


def uv_pytest_args() -> list[str] | None:
    """uv arguments that expose pytest for the project in cwd, or None."""
    try:
        return _uv_pytest_args()
    except (AttributeError, TypeError):
        return None  # unexpected pyproject shape: fall back to other runners


def _uv_pytest_args() -> list[str] | None:
    try:
        text = Path("pyproject.toml").read_text()
    except OSError:
        return None
    data = parse_toml(text)
    if data is None:
        data = parse_light_toml(text)
    project = data.get("project", {})
    if contains_pytest(project.get("dependencies", [])):
        return ["run"]
    optional = project.get("optional-dependencies", {})
    if isinstance(optional, dict):
        extra = choose_name(
            [n for n, deps in optional.items() if contains_pytest(deps)]
        )
        if extra:
            return ["run", "--extra", extra]
    groups = data.get("dependency-groups", {})
    if isinstance(groups, dict):
        group = choose_name([n for n in groups if group_contains_pytest(groups, n)])
        if group:
            return ["run", "--group", group]
    # Workspace dev dependencies may live only at the workspace root. Detect an
    # existing workspace environment, then let uv itself confirm membership and
    # interpreter selection in the bounded no-sync import probe. Never guess globs.
    for directory in Path.cwd().parents:
        try:
            parent_text = (directory / "pyproject.toml").read_text()
        except OSError:
            continue
        parent = parse_toml(parent_text)
        if isinstance(parent, dict):
            tools = parent.get("tool", {})
            uv = tools.get("uv", {}) if isinstance(tools, dict) else {}
            workspace = uv.get("workspace") if isinstance(uv, dict) else None
            is_workspace = isinstance(workspace, dict)
        else:
            is_workspace = bool(
                re.search(r"(?m)^\s*\[tool\.uv\.workspace\]", parent_text)
            )
        if is_workspace and (directory / ".venv" / "bin" / "pytest").is_file():
            return ["run"]
    return None


def package_json_has_script(script: str) -> bool:
    try:
        data = json.loads(Path("package.json").read_text())
    except (OSError, ValueError):
        return False
    scripts = data.get("scripts") if isinstance(data, dict) else None
    return isinstance(scripts, dict) and isinstance(scripts.get(script), str)


def package_script_runner() -> tuple[str, str] | None:
    if not os.path.isfile("package.json"):
        return None
    has = shutil.which
    if os.path.isfile("yarn.lock") and has("yarn"):
        return "yarn", "yarn"
    if (os.path.isfile("bun.lock") or os.path.isfile("bun.lockb")) and has("bun"):
        return "bun", "bun"
    for name in ("npm", "yarn", "bun"):
        if has(name):
            return name, name
    return None


# --- Hook -----------------------------------------------------------------


class Hook:
    def __init__(self) -> None:
        env = os.environ
        self.pi_runtime = False
        self.session = "default"
        self.project_cwd = ""
        self.diff_limit = _int_or(env.get("TEST_RUNNER_DIFF_FALLBACK_LIMIT"), 50)
        self.full = env.get("TEST_RUNNER_FULL", "0")
        self.debug = env.get("TEST_RUNNER_DEBUG", "0") == "1"
        self.timeout_secs = normalize_timeout(env.get("TEST_RUNNER_TIMEOUT_SECS", "90"))
        self.project_fallback = env.get("HOOK_PROJECT_FALLBACK", "0")
        self.tests_ran = False
        self.tests_passed = False
        self.commands_completed = False
        self.incomplete = False
        # A timed-out run leaves the untested files pending for the next Stop.
        self.timed_out = False
        self.tree_fingerprint_value = ""
        self.attempt_fingerprint_value = ""
        self.report_files: list[str] = []
        self.active_pgid = 0
        self.makefile_covered: set[str] = set()
        self._git_paths: dict[str, str] | None = None
        self._js_runner_cache: dict[str, tuple[tuple[str, str] | None, int]] = {}

    # logging

    def log(self, color: str, tag: str, message: str) -> None:
        sys.stderr.write(f"{color}[{tag}]{NC} {message}\n")
        sys.stderr.flush()

    def log_debug(self, message: str) -> None:
        if self.debug:
            self.log(CYAN, "DEBUG", message)

    def log_info(self, message: str) -> None:
        self.log(BLUE, "INFO", message)

    def log_warn(self, message: str) -> None:
        self.log(YELLOW, "WARN", message)

    def say(self, message: str) -> None:
        sys.stderr.write(message + "\n")
        sys.stderr.flush()

    def report_incomplete(self, message: str) -> None:
        self.incomplete = True
        self.log_warn(message)

    def show(self, output: str) -> None:
        compact = compact_output(output)
        if compact:
            self.say(compact)

    # lifecycle

    def finish(self) -> None:
        self.cancel_active()
        for path in self.report_files:
            try:
                os.unlink(path)
            except OSError:
                pass
        self.report_files = []
        if self.pi_runtime:
            sys.stdout.write('{"decision":"allow"}\n')
            sys.stdout.flush()
        sys.exit(0)

    def cancel_active(self) -> None:
        if self.active_pgid:
            kill_group(self.active_pgid, signal.SIGKILL)
            self.active_pgid = 0

    def on_signal(self, _signum, _frame) -> None:
        self.finish()

    def read_input(self) -> bool:
        raw = os.environ.pop("HOOK_INPUT_JSON", "")
        if not raw:
            try:
                if sys.stdin is not None and not sys.stdin.isatty():
                    raw = sys.stdin.buffer.read().decode("utf-8", errors="strict")
            except UnicodeDecodeError:
                raw = "\x00"  # fails metadata parsing below
            except (OSError, ValueError):
                self.report_incomplete("Cannot read hook input; tests skipped")
                return False
        try:
            self.pi_runtime, self.project_cwd, self.session = parse_metadata(raw)
        except Exception:
            self.report_incomplete(
                "Cannot read hook metadata: invalid input; tests skipped"
            )
            return False
        return True

    def remaining(self) -> float:
        return self.timeout_secs - (time.monotonic() - START)

    # process execution

    def run_with_deadline(self, budget: float, argv: list[str]) -> tuple[int, str]:
        """Run argv in its own process group with a wall-clock deadline.

        A hung or slow test process, and any children it spawns (`go build`,
        `uv sync`, a Gradle daemon), cannot hold the Stop hook past its own
        timeout. Returns (exit code, combined stdout/stderr): 124 when the
        deadline fired, 125 when capture failed or output overflowed.
        """
        try:
            proc = subprocess.Popen(
                argv,
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.STDOUT,
                start_new_session=True,
            )
        except FileNotFoundError:
            return 127, f"{argv[0]}: command not found\n"
        except OSError as error:
            return 126, f"{argv[0]}: {error.strerror}\n"
        pgid = proc.pid
        self.active_pgid = pgid
        deadline = time.monotonic() + budget
        chunks: list[bytes] = []
        total = 0
        overflow = expired = False
        stream = proc.stdout
        assert stream is not None
        fd = stream.fileno()
        try:
            while True:
                wait = deadline - time.monotonic()
                if wait <= 0:
                    expired = True
                    break
                if not select.select([fd], [], [], wait)[0]:
                    continue
                chunk = os.read(fd, 65536)
                if not chunk:
                    break
                chunks.append(chunk[: max(0, OUTPUT_LIMIT_BYTES - total)])
                total += len(chunk)
                if total > OUTPUT_LIMIT_BYTES:
                    overflow = True
                    break
            if overflow:
                kill_group(pgid, signal.SIGKILL)
            elif not expired:
                try:
                    proc.wait(timeout=max(0.0, deadline - time.monotonic()))
                except subprocess.TimeoutExpired:
                    expired = True
            if expired:
                terminate_group(proc)
            proc.wait()
        finally:
            stream.close()
            self.active_pgid = 0
        returncode = proc.returncode
        code = 128 - returncode if returncode < 0 else returncode
        # Only classify as a timeout when the process died to a signal: a command
        # that finished between the deadline and the kill keeps its real exit code.
        if expired and code > 128:
            code = 124
        output = b"".join(chunks).decode(errors="replace")
        if overflow:
            output += f"\nTest command output exceeded {OUTPUT_LIMIT_BYTES} bytes\n"
            code = 125
        return code, output

    def run_test_compact(
        self, label: str, report_kind: str, report_file: str, argv: list[str]
    ) -> int:
        remaining = self.remaining()
        if remaining <= 0:
            self.timed_out = True
            self.log_warn(f"skipped: timeout — no budget left to run {label}")
            return 0
        self.tests_ran = True
        self.log_info("Running: " + " ".join(argv))
        code, captured = self.run_with_deadline(remaining, argv)
        # Go streams its JSON report on stdout; other runners print their output.
        is_go = report_kind == "go-json"
        output = "" if is_go else captured
        if code == 124:
            self.timed_out = True
            self.log_warn(
                f"skipped: timeout — {label} exceeded {self.timeout_secs}s budget"
            )
            self.show(output)
            return 0
        if code == 125:
            self.report_incomplete(
                f"{label}: command capture unavailable or output limit exceeded "
                "(exit 125)"
            )
            self.show(captured[:8192] if is_go else output)
            return 0
        if report_kind:
            if self.remaining() <= 0:
                self.timed_out = True
                self.report_incomplete(
                    f"{label}: timeout before test results could be verified"
                )
                return 0
            try:
                executed, failed, diagnostics = read_report(
                    report_kind, report_file, captured if is_go else ""
                )
            except ValueError as error:
                self.report_incomplete(f"{label}: {compact_output(str(error))}")
                self.show(captured[:8192] if is_go else output)
                return 0 if code == 0 else 2
            if is_go:
                output = diagnostics
            elif diagnostics:
                output += "\n" + diagnostics
            if code == 0 and failed > 0:
                self.report_incomplete(
                    f"{label}: report contains failed tests despite exit 0"
                )
                self.show(output)
                return 0
            if code == 0 and executed == 0:
                self.report_incomplete(f"{label}: no tests executed")
                return 0
        if code == 0:
            if report_kind:
                self.tests_passed = True
            else:
                self.commands_completed = True
                self.report_incomplete(
                    f"{label} completed with exit 0; "
                    "test collection is not verified for this runner"
                )
            self.log_debug(f"{label} completed")
            return 0
        self.log_warn(f"{label} failed with exit {code}")
        self.show(output)
        return 2

    def run_and_capture(self, label: str, argv: list[str]) -> int:
        kind = "go-json" if argv[:2] == ["go", "test"] else ""
        return self.run_test_compact(label, kind, "", argv)

    def run_js_reported_tests(self, label: str, kind: str, argv: list[str]) -> int:
        try:
            handle, report = tempfile.mkstemp()
        except OSError:
            self.report_incomplete("Cannot create JS test report file")
            return 0
        os.close(handle)
        self.report_files.append(report)
        if kind == "vitest":
            report_kind, extra = (
                "js-json",
                ["--reporter=json", f"--outputFile={report}"],
            )
        elif kind == "jest":
            report_kind, extra = "js-json", ["--json", f"--outputFile={report}"]
        else:
            report_kind = "bun-junit"
            extra = ["--reporter=junit", f"--reporter-outfile={report}"]
        code = self.run_test_compact(label, report_kind, report, [*argv, *extra])
        try:
            os.unlink(report)
        except OSError:
            pass
        return code

    def run_pytest_compact(self, label: str, argv: list[str]) -> int:
        """Like run_test_compact, but pytest exit 5 (no tests collected) is a skip."""
        remaining = self.remaining()
        if remaining <= 0:
            self.timed_out = True
            self.log_warn(f"skipped: timeout — no budget left to run {label}")
            return 0
        self.tests_ran = True
        self.log_info("Running: " + " ".join(argv))
        code, output = self.run_with_deadline(remaining, argv)
        if code == 124:
            self.timed_out = True
            self.log_warn(
                f"skipped: timeout — {label} exceeded {self.timeout_secs}s budget"
            )
            self.show(output)
            return 0
        if code == 5:
            self.incomplete = True
            self.log_info(f"skipped: {label} collected no tests")
            return 0
        if code == 0:
            self.tests_passed = True
            self.log_debug(f"{label} passed")
            return 0
        self.log_warn(f"{label} failed with exit {code}")
        self.show(output)
        return 2

    # git state

    def git(self, *args: str) -> subprocess.CompletedProcess | None:
        try:
            return subprocess.run(
                ["git", *args],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.PIPE,
                stderr=subprocess.DEVNULL,
                check=False,
            )
        except OSError:
            return None

    def git_paths(self) -> dict[str, str]:
        """Resolve the per-session state files with one git call."""
        if self._git_paths is not None:
            return self._git_paths
        paths: dict[str, str] = {}
        self._git_paths = paths
        probe = self.git("rev-parse", "--git-dir", "--show-prefix")
        if probe is None or probe.returncode != 0:
            return paths
        lines = probe.stdout.decode(errors="replace").split("\n")
        scope = lines[1] if len(lines) > 1 else ""
        safe = safe_session_id(self.session)
        names = {
            "state": f"{STATE_NAMESPACE}/{scope}hook-files-{safe}",
            "fingerprint": f"{STATE_NAMESPACE}/{scope}hook-tree-{safe}",
        }
        args = ["rev-parse"]
        for name in names.values():
            args += ["--git-path", name]
        resolved = self.git(*args)
        if resolved is None or resolved.returncode != 0:
            return paths
        values = resolved.stdout.decode(errors="replace").split("\n")
        if len(values) >= 2 and all(values[:2]):
            paths["state"] = os.path.abspath(values[0])
            paths["fingerprint"] = os.path.abspath(values[1])
            paths["attempt"] = f"{paths['state']}.attempt"
        return paths

    def state_path(self) -> str:
        return self.git_paths().get("state", "")

    def in_git(self) -> bool:
        return bool(self.git_paths())

    def tree_fingerprint(self) -> str:
        """Snapshot code/config changes, including untracked file contents.

        An attempt is not a pass: keep pending files after problems but don't
        repeat unchanged failures on every Stop. TEST_RUNNER_FULL bypasses
        attempt suppression.
        """
        if not self.in_git():
            return ""
        digest = hashlib.sha256()
        diff = self.git("diff", "--relative", "--no-ext-diff", "HEAD")
        if diff is not None and diff.returncode == 0:
            digest.update(diff.stdout)
        untracked = self.git("ls-files", "--others", "--exclude-standard")
        names = (
            untracked.stdout.decode(errors="replace").split("\n") if untracked else []
        )
        for name in sorted(filter(None, names)):
            if path_is_excluded(name):
                continue
            if (
                not has_code_extension(name)
                and os.path.basename(name) not in MANIFEST_NAMES
            ):
                continue
            digest.update(name.encode(errors="replace") + b"\n")
            try:
                digest.update(hashlib.sha256(Path(name).read_bytes()).digest())
            except OSError:
                pass
        return digest.hexdigest()

    def tree_unchanged_since_last_run(self) -> bool:
        path = self.git_paths().get("fingerprint", "")
        try:
            stored = Path(path).read_text().strip() if path else ""
        except OSError:
            return False
        return bool(stored) and stored == self.tree_fingerprint()

    def attempt_fingerprint(self) -> str:
        digest = hashlib.sha256()
        for part in (
            self.tree_fingerprint_value,
            self.project_fallback,
            str(self.timeout_secs),
            str(self.diff_limit),
        ):
            digest.update(part.encode() + b"\n")
        state = self.state_path()
        if state and os.path.isfile(state):
            try:
                digest.update(Path(state).read_bytes())
            except OSError:
                pass
        return digest.hexdigest()

    def previous_attempt_matches(self) -> bool:
        path = self.git_paths().get("attempt", "")
        if not path or not self.attempt_fingerprint_value:
            return False
        try:
            with open(path) as stream:
                return stream.readline().rstrip("\n") == self.attempt_fingerprint_value
        except OSError:
            return False

    def record_incomplete_attempt(self) -> None:
        path = self.git_paths().get("attempt", "")
        if not path or not self.attempt_fingerprint_value:
            return
        try:
            os.makedirs(os.path.dirname(path), exist_ok=True)
            Path(path).write_text(self.attempt_fingerprint_value + "\n")
        except OSError:
            pass

    def clear_hook_state(self) -> None:
        """Truncate rather than remove the file list.

        An empty state file tells the next Stop "nothing recorded as pending",
        so collect_focus_files falls through to the fingerprint check instead of
        trusting an absent file straight into a git diff fallback that would
        re-run tests for every still-dirty file.
        """
        paths = self.git_paths()
        if "attempt" in paths:
            try:
                os.unlink(paths["attempt"])
            except OSError:
                pass
        if "state" in paths:
            try:
                os.makedirs(os.path.dirname(paths["state"]), exist_ok=True)
                Path(paths["state"]).write_text("")
            except OSError:
                pass
        # Snapshot the tree we just finished testing, so the next Stop can tell
        # a genuine no-op from an untracked edit smart-lint never saw.
        if "fingerprint" in paths:
            try:
                os.makedirs(os.path.dirname(paths["fingerprint"]), exist_ok=True)
                fingerprint = self.tree_fingerprint_value or self.tree_fingerprint()
                Path(paths["fingerprint"]).write_text(fingerprint + "\n")
            except OSError:
                pass

    # focus files

    def diff_fallback_files(self) -> set[str]:
        if not self.in_git():
            return set()
        names: set[str] = set()
        for args in (
            (
                "diff",
                "--relative",
                "--name-only",
                "--diff-filter=ACMRTUXB",
                "--cached",
                "HEAD",
            ),
            ("diff", "--relative", "--name-only", "--diff-filter=ACMRTUXB"),
            ("ls-files", "--others", "--exclude-standard"),
        ):
            result = self.git(*args)
            if result is not None and result.returncode == 0:
                names.update(result.stdout.decode(errors="replace").split("\n"))
        return names

    def collect_focus_files(self) -> list[str] | None:
        """Return hook-relative code files, or None when discovery is incomplete."""
        root = os.path.realpath(os.getcwd())
        state = self.state_path()
        source = "session state"
        try:
            pending = Path(state).read_text(errors="replace") if state else ""
        except OSError:
            pending = ""
        state_exists = bool(state) and os.path.isfile(state)
        if pending:
            # Recorded edits take precedence over the fingerprint check below.
            candidates = set(pending.split("\n"))
        elif state_exists and self.tree_unchanged_since_last_run():
            # The state file exists but is empty (clear_hook_state concluded a
            # run) and the tree still matches that moment's fingerprint: nothing
            # changed since, including edits smart-lint doesn't track.
            source = "session state (tree unchanged since last run)"
            candidates = set()
        elif os.environ.get("PI_SUBAGENT_CHILD") == "1":
            source = "subagent child without hook state"
            candidates = set()
        else:
            source = "git diff fallback"
            candidates = self.diff_fallback_files()
        focus = set()
        for name in candidates:
            if not name:
                continue
            relative = hook_relative_file(root, name)
            if (
                relative
                and os.path.isfile(relative)
                and not path_is_excluded(relative)
                and has_code_extension(relative)
            ):
                focus.add(relative)
        if source == "git diff fallback" and len(focus) > self.diff_limit:
            self.report_incomplete(
                "Skipping focused tests: diff fallback exceeded "
                f"TEST_RUNNER_DIFF_FALLBACK_LIMIT={self.diff_limit}"
            )
            return None
        self.log_debug(f"Focus-file source: {source}")
        return sorted(focus)

    # test runners

    def project_fallback_enabled(self) -> bool:
        return self.project_fallback == "1" and not os.path.isfile(".nohooks-project")

    def run_package_test_script(self, script: str) -> int:
        if not package_json_has_script(script):
            return 1
        runner = package_script_runner()
        if runner is None:
            return 1
        kind, binary = runner
        if kind == "npm":
            return self.run_and_capture(
                f"npm {script}", [binary, "run", "--silent", script]
            )
        return self.run_and_capture(f"{kind} {script}", [binary, "run", script])

    def run_package_test_fallback(self) -> int:
        if not self.project_fallback_enabled() or self.tests_ran:
            return 0
        for script in TEST_TARGETS:
            if package_json_has_script(script):
                return self.run_package_test_script(script)
        self.log_debug("No test/tests/check/verify package scripts found")
        return 0

    def run_nearest_makefile_tests(self, files: list[str]) -> int:
        self.makefile_covered = set()
        if not self.project_fallback_enabled():
            return 0
        pairs = set()
        for path in files:
            makefile = nearest_non_root_makefile(path)
            target = makefile_target(makefile) if makefile else None
            if makefile and target:
                self.makefile_covered.add(path)
                pairs.add((dirname(makefile), target))
        status = 0
        for directory, target in sorted(pairs):
            if self.run_and_capture(
                f"make {target}", ["make", "-C", directory, target]
            ):
                status = 2
        return status

    def run_project_test_groups(self, manifest: str, files: list[str]) -> int:
        if not files:
            return 0
        owners = [
            self.js_effective_project_root(path)
            if manifest == "package.json"
            else nearest_project_root(path, manifest)
            for path in files
        ]
        old_pwd = logical_cwd()
        status = 0
        for root in sorted(set(owners)):
            group = [
                path if root == "." else path.removeprefix(f"{root}/")
                for index, path in enumerate(files)
                if owners[index] == root
            ]
            try:
                chdir(f"{old_pwd}/{root}")
            except OSError:
                status = 2
                continue
            try:
                if manifest == "pyproject.toml":
                    # uv may select an existing environment, but must never
                    # sync/install into it.
                    with scoped_env("UV_NO_SYNC", "1"):
                        code = self.run_python_project_tests(root, group)
                elif manifest == "go.mod":
                    code = self.run_go_project_tests(root, group)
                else:
                    code = self.run_javascript_project_tests(root, group)
            finally:
                chdir(old_pwd)
            if code:
                status = 2
        return status

    # Python

    def run_python_tests(self, files: list[str]) -> int:
        return self.run_project_test_groups(
            "pyproject.toml", [f for f in files if f.endswith(".py")]
        )

    def index_python_tests(self) -> list[str]:
        """Test modules under tests/ or test/ directories, pruning child projects."""

        def prune(path: str, name: str) -> bool:
            return name in PRUNED_PYTHON_DIRS or os.path.isfile(
                f"{path}/pyproject.toml"
            )

        def is_test_module(name: str) -> bool:
            return fnmatch.fnmatchcase(name, "test_*.py") or fnmatch.fnmatchcase(
                name, "*_test.py"
            )

        found = []
        for path in find_paths(".", prune=prune, match=is_test_module):
            relative = path.removeprefix("./")
            if {"tests", "test"} & set(relative.split("/")[:-1]):
                found.append(relative)
        return found

    def run_python_project_tests(self, root: str, files: list[str]) -> int:
        if root != ".":
            self.log_info(f"Python tests in {root}")
        needs_mapping = any(
            not fnmatch.fnmatchcase(os.path.basename(f), "test_*.py")
            and not fnmatch.fnmatchcase(os.path.basename(f), "*_test.py")
            for f in files
        )
        index: list[str] = []
        if needs_mapping:
            remaining = self.remaining()
            if remaining <= 0:
                self.timed_out = True
                self.report_incomplete(
                    f"Python test discovery skipped: timeout in {root}"
                )
                return 0
            index = self.index_python_tests()
        tests: set[str] = set()
        for path in files:
            base = os.path.basename(path)
            # Only genuine pytest test modules (test_*.py / *_test.py) are valid
            # targets. Support files under a test dir (conftest.py, __init__.py,
            # fixtures) collect nothing (exit 5), so route them through source
            # mapping, which finds the related test module if one exists.
            if fnmatch.fnmatchcase(base, "test_*.py") or fnmatch.fnmatchcase(
                base, "*_test.py"
            ):
                tests.add(path)
                continue
            stem = base.removesuffix(".py")
            directory = dirname(path)
            mapped = {
                candidate
                for candidate in (
                    f"{directory}/test_{stem}.py",
                    f"{directory}/{stem}_test.py",
                )
                if os.path.isfile(candidate)
            }
            mapped.update(
                candidate
                for candidate in index
                if os.path.basename(candidate) in (f"test_{stem}.py", f"{stem}_test.py")
            )
            if not mapped:
                self.report_incomplete(
                    f"No focused Python tests found for {path} in {root}"
                )
            tests |= mapped
        if not tests:
            return 0
        code, runner = self.pytest_runner_command()
        if code == 124:
            self.timed_out = True
            self.report_incomplete(
                f"skipped: timeout selecting Python environment in {root}"
            )
            return 0
        if code not in (0, 1):
            self.report_incomplete(
                f"Cannot select Python environment in {root} (exit {code})"
            )
            return 0
        if not runner:
            self.report_incomplete("pytest not found — skipping focused Python tests")
            return 0
        return self.run_pytest_compact(
            "Python tests", [*runner, *PYTEST_ARGS, *sorted(tests)]
        )

    def pytest_runner_command(self) -> tuple[int, list[str]]:
        """Select pytest: (0, argv), (1, []) when none, (124, []) on timeout."""
        if shutil.which("uv") and os.path.isfile("pyproject.toml"):
            uv_args = uv_pytest_args()
            if uv_args:
                remaining = self.remaining()
                if remaining <= 0:
                    return 124, []
                code, _ = self.run_with_deadline(
                    remaining, ["uv", *uv_args, "python", "-c", "import pytest"]
                )
                if code == 124:
                    return 124, []
                if code == 0:
                    return 0, ["uv", *uv_args, "pytest"]
        if os.access(".venv/bin/pytest", os.X_OK) and os.path.isfile(
            ".venv/bin/pytest"
        ):
            return 0, [".venv/bin/pytest"]
        if shutil.which("python3"):
            remaining = self.remaining()
            if remaining <= 0:
                return 124, []
            code, _ = self.run_with_deadline(
                remaining, ["python3", "-c", "import pytest"]
            )
            if code == 124:
                return 124, []
            if code == 0:
                return 0, ["python3", "-m", "pytest"]
        return 1, []

    # Go

    def run_go_tests(self, files: list[str]) -> int:
        return self.run_project_test_groups(
            "go.mod", [f for f in files if f.endswith(".go")]
        )

    def run_go_project_tests(self, root: str, files: list[str]) -> int:
        if root != ".":
            self.log_info(f"Go tests in {root}")
        packages = sorted(
            {
                "." if dirname(f) == "." else f"./{dirname(f)}"
                for f in files
                if f.endswith(".go")
            }
        )
        if not packages:
            return 0
        if not shutil.which("go"):
            self.report_incomplete("go not found — skipping focused Go tests")
            return 0
        status = 0
        for package in packages:
            if self.run_and_capture(
                "Go tests", ["go", "test", "-json", "-failfast", package]
            ):
                status = 2
        return status

    # Rust

    def run_rust_tests(self, files: list[str]) -> int:
        manifests = set()
        for path in files:
            if not (
                path.endswith(".rs")
                or path in CODE_NAMES
                and path.startswith(("Cargo", "rust-"))
            ):
                continue
            manifest = rust_nearest_manifest(path)
            if manifest:
                manifests.add(manifest)
        if not manifests:
            return 0
        if not shutil.which("cargo"):
            self.report_incomplete("cargo not found — skipping focused Rust tests")
            return 0
        status = 0
        for manifest in sorted(manifests):
            argv = ["cargo", "test", "--manifest-path", manifest, "--all-targets"]
            if self.run_and_capture("Rust tests", argv):
                status = 2
        return status

    # C#

    def run_csharp_tests(self, files: list[str]) -> int:
        targets = set()
        for path in files:
            if path.endswith((".cs", ".csproj", ".sln", ".props", ".targets")):
                target = csharp_test_target(path)
                if target:
                    targets.add(target)
        if not targets:
            return 0
        if not shutil.which("dotnet"):
            self.report_incomplete("dotnet not found — skipping focused C# tests")
            return 0
        status = 0
        for target in sorted(targets):
            if self.run_and_capture("C# tests", ["dotnet", "test", target]):
                status = 2
        return status

    # JVM

    def jvm_run_gradle_tests(self, root: str, task: str, test_filter: str = "") -> int:
        extra = ["--tests", test_filter] if test_filter else []
        if os.access(f"{root}/gradlew", os.X_OK):
            old_pwd = logical_cwd()
            try:
                chdir(root)
            except OSError:
                return 0
            try:
                return self.run_and_capture(
                    "JVM tests (Gradle)", ["./gradlew", task, *extra]
                )
            finally:
                chdir(old_pwd)
        if shutil.which("gradle"):
            return self.run_and_capture(
                "JVM tests (Gradle)", ["gradle", "-p", root, task, *extra]
            )
        self.report_incomplete("gradle not found — skipping focused JVM Gradle tests")
        return 0

    def jvm_run_maven_tests(self, pom: str, test_filter: str = "") -> int:
        directory = dirname(pom)
        extra = [f"-Dtest={test_filter}"] if test_filter else []
        if os.access(f"{directory}/mvnw", os.X_OK):
            old_pwd = logical_cwd()
            try:
                chdir(directory)
            except OSError:
                return 0
            try:
                return self.run_and_capture(
                    "JVM tests (Maven)", ["./mvnw", "-q", *extra, "test"]
                )
            finally:
                chdir(old_pwd)
        if shutil.which("mvn"):
            argv = ["mvn", "-q", "-f", pom, *extra, "test"]
            return self.run_and_capture("JVM tests (Maven)", argv)
        self.report_incomplete("mvn not found — skipping focused JVM Maven tests")
        return 0

    def run_jvm_tests(self, files: list[str]) -> int:
        jobs = set()
        for path in files:
            if not (
                path.endswith((".java", ".kt", ".kts"))
                or path
                in ("pom.xml", "build.gradle", "settings.gradle", "gradle.properties")
            ):
                continue
            root = jvm_nearest_gradle_root(path)
            if root and jvm_gradle_available(root):
                project_dir = jvm_nearest_gradle_project_dir(root, path)
                test_filter = jvm_test_filter(path) or ""
                if not test_filter and os.path.basename(path) not in JVM_BUILD_FILES:
                    test_filter = jvm_find_tests_for_source(project_dir, path) or ""
                jobs.add(("g", root, jvm_gradle_test_task(root, path), test_filter))
                continue
            pom = jvm_nearest_pom(path)
            if pom and jvm_maven_available(pom):
                test_filter = jvm_test_filter(path) or ""
                if not test_filter and os.path.basename(path) not in JVM_BUILD_FILES:
                    test_filter = jvm_find_tests_for_source(dirname(pom), path) or ""
                jobs.add(("m", pom, "test", test_filter))
        status = 0
        for kind, target, task, test_filter in sorted(
            jobs, key=lambda job: "|".join(job)
        ):
            if kind == "g":
                code = self.jvm_run_gradle_tests(target, task, test_filter)
            else:
                code = self.jvm_run_maven_tests(target, test_filter)
            if code:
                status = 2
        return status

    def run_full_jvm_tests(self) -> int:
        names = {
            "settings.gradle",
            "settings.gradle.kts",
            "gradlew",
            "build.gradle",
            "build.gradle.kts",
        }
        roots = sorted(find_paths(".", maxdepth=3, match=names.__contains__, dirs=True))
        if roots:
            root = dirname(roots[0])
            if jvm_gradle_available(root):
                return self.jvm_run_gradle_tests(root, "test")
            self.report_incomplete("gradle not found — skipping full JVM Gradle tests")
        poms = sorted(find_paths(".", maxdepth=4, match=lambda n: n == "pom.xml"))
        if poms:
            if jvm_maven_available(poms[0]):
                return self.jvm_run_maven_tests(poms[0])
            self.report_incomplete("mvn not found — skipping full JVM Maven tests")
        return 1

    # JavaScript

    def js_runner_command(self) -> tuple[tuple[str, str] | None, int]:
        """Select a JS runner for cwd: ((kind, bin), 0), (None, 1) when a config
        exists but its tool is missing, or (None, 2) when nothing applies."""
        cwd = os.getcwd()
        if cwd in self._js_runner_cache:
            return self._js_runner_cache[cwd]
        result = self._js_runner_command()
        self._js_runner_cache[cwd] = result
        return result

    def _js_runner_command(self) -> tuple[tuple[str, str] | None, int]:
        has_test_config = False
        for kind in ("vitest", "jest"):
            if js_config_exists(kind):
                has_test_config = True
                binary = resolve_node_tool(kind)
                if binary:
                    return (kind, binary), 0
        if has_test_config:
            return None, 1
        if shutil.which("bun") and (
            os.path.isfile("bun.lockb") or os.path.isfile("bun.lock")
        ):
            return ("bun", "bun"), 0
        return None, 2

    def js_effective_project_root(self, path: str) -> str:
        root = nearest_project_root(path, "package.json")
        old_pwd = logical_cwd()
        try:
            while True:
                try:
                    chdir(f"{old_pwd}/{root}")
                    runner, code = self.js_runner_command()
                finally:
                    chdir(old_pwd)
                if runner or code == 1 or root == ".":
                    return root
                root = dirname(root)
        finally:
            chdir(old_pwd)

    def run_javascript_tests(self, files: list[str]) -> int:
        return self.run_project_test_groups(
            "package.json", [f for f in files if f.endswith(JS_EXTENSIONS)]
        )

    def index_js_test_candidates(self, sources: list[str]) -> list[str]:
        search_dirs = ["tests", "test", "src"]
        for root in sorted({nearest_project_root(s, "package.json") for s in sources}):
            if root != ".":
                search_dirs += [f"{root}/tests", f"{root}/test", f"{root}/src"]
        found: list[str] = []
        for directory in search_dirs:
            if os.path.isdir(directory):
                found += js_test_files_in(
                    directory, maxdepth=None, prune=has_package_json
                )
        # Adjacent tests outside the recursively indexed roots need one scan per dir.
        adjacent = {
            path.rsplit("/", 1)[0] if "/" in path else "."
            for path in sources
            if not path.startswith(("tests/", "test/", "src/"))
        }
        for directory in sorted(adjacent):
            found += js_test_files_in(directory, maxdepth=1, prune=lambda *_: True)
        return found

    def run_javascript_project_tests(self, root: str, files: list[str]) -> int:
        if root != ".":
            self.log_info(f"JS tests in {root}")
        tests: set[str] = set()
        sources: set[str] = set()
        for path in files:
            if not path.endswith(JS_EXTENSIONS):
                continue
            if is_js_test_file(path) and js_file_has_tests(path):
                tests.add(path)
            else:
                sources.add(path)
        if not sources and not tests:
            return 0
        runner, _ = self.js_runner_command()
        if not runner:
            self.report_incomplete(
                "No focused JS test runner found — skipping JS tests"
            )
            return 0
        kind, binary = runner
        status = 0
        if kind == "vitest":
            if sources:
                argv = [
                    binary,
                    "related",
                    *sorted(sources),
                    "--run",
                    "--passWithNoTests",
                ]
                status |= (
                    bool(
                        self.run_js_reported_tests(
                            "JS related tests (vitest)", kind, argv
                        )
                    )
                    * 2
                )
            if tests:
                argv = [binary, "run", *sorted(tests), "--passWithNoTests"]
                status |= (
                    bool(self.run_js_reported_tests("JS tests (vitest)", kind, argv))
                    * 2
                )
        elif kind == "jest":
            if sources:
                argv = [
                    binary,
                    "--findRelatedTests",
                    *sorted(sources),
                    "--passWithNoTests",
                ]
                status |= (
                    bool(
                        self.run_js_reported_tests(
                            "JS related tests (jest)", kind, argv
                        )
                    )
                    * 2
                )
            if tests:
                argv = [binary, *sorted(tests), "--passWithNoTests"]
                status |= (
                    bool(self.run_js_reported_tests("JS tests (jest)", kind, argv)) * 2
                )
        else:
            if sources:
                candidates = self.index_js_test_candidates(sorted(sources))
                for path in sorted(sources):
                    tests.update(find_js_tests_for_source(path, candidates))
            if not tests:
                return 0
            argv = ["bun", "test", "--isolate", *sorted(tests)]
            status |= (
                bool(self.run_js_reported_tests("JS tests (bun)", "bun", argv)) * 2
            )
        return status

    def run_full_javascript_tests(self) -> int:
        runner, _ = self.js_runner_command()
        if not runner:
            return 1
        kind, binary = runner
        if kind == "vitest":
            return self.run_js_reported_tests(
                "vitest", kind, [binary, "run", "--passWithNoTests"]
            )
        if kind == "jest":
            return self.run_js_reported_tests(
                "jest", kind, [binary, "--passWithNoTests"]
            )
        return self.run_js_reported_tests(
            "bun test", "bun", ["bun", "test", "--isolate"]
        )

    # shell

    def run_shell_tests(self, files: list[str]) -> int:
        tests = set()
        for path in files:
            if path.endswith(".bats"):
                tests.add(path)
            elif path.endswith((".sh", ".bash")):
                base = os.path.basename(path).rsplit(".", 1)[0]
                wanted = {f"test_{base}.bats", f"{base}_test.bats"}
                for directory in ("tests", "test"):
                    if os.path.isdir(directory):
                        tests.update(find_paths(directory, match=wanted.__contains__))
        if not tests:
            return 0
        if not shutil.which("bats"):
            self.report_incomplete("bats not found — skipping focused shell tests")
            return 0
        return self.run_and_capture("Shell tests", ["bats", *sorted(tests)])

    def run_full_shell_tests(self) -> int:
        tests: set[str] = set()
        for directory in ("tests", "test"):
            if os.path.isdir(directory):
                tests.update(find_paths(directory, match=lambda n: n.endswith(".bats")))
        if not tests:
            return 1
        if not shutil.which("bats"):
            self.report_incomplete("bats not found — skipping full shell tests")
            return 0
        return self.run_and_capture("Shell tests", ["bats", *sorted(tests)])

    # explicit full-suite override

    def run_full_override(self) -> int:
        with scoped_env("UV_NO_SYNC", "1"):
            return self._run_full_override()

    def _run_full_override(self) -> int:
        self.log_warn("TEST_RUNNER_FULL=1 set — running project-level tests")
        if os.path.isfile("Makefile"):
            for target in TEST_TARGETS:
                if makefile_has_target("Makefile", target):
                    return self.run_and_capture(f"make {target}", ["make", target])
        if os.path.isfile("go.mod") and shutil.which("go"):
            return self.run_and_capture(
                "go test", ["go", "test", "-json", "-failfast", "./..."]
            )
        if os.path.isfile("Cargo.toml"):
            if shutil.which("cargo"):
                return self.run_and_capture(
                    "cargo test", ["cargo", "test", "--all-targets"]
                )
            self.report_incomplete("cargo not found — skipping full Rust tests")
        status = self.run_full_jvm_tests()
        if status in (0, 2):
            return status
        target = csharp_full_test_target()
        if target:
            if shutil.which("dotnet"):
                return self.run_and_capture("dotnet test", ["dotnet", "test", target])
            self.report_incomplete("dotnet not found — skipping full C# tests")
        code, runner = self.pytest_runner_command()
        if code == 124:
            self.timed_out = True
            self.report_incomplete("skipped: timeout selecting Python environment")
            return 0
        if runner:
            return self.run_pytest_compact("pytest", [*runner, *PYTEST_ARGS])
        if os.path.isfile("package.json"):
            for script in TEST_TARGETS:
                if package_json_has_script(script):
                    return self.run_package_test_script(script)
        status = self.run_full_javascript_tests()
        if status in (0, 2):
            return status
        status = self.run_full_shell_tests()
        if status in (0, 2):
            return status
        self.report_incomplete("No full project test runner found")
        return 0

    # entry point

    def banner(self) -> None:
        self.say("")
        self.say("🧪 Running focused tests...")
        self.say("─────────────────────────")

    def run(self) -> None:
        if not self.read_input():
            return
        if self.project_cwd:
            try:
                chdir(self.project_cwd)
            except OSError:
                self.report_incomplete("Cannot enter hook project cwd; tests skipped")
                return
        self.log_debug(f"TEST_RUNNER_TIMEOUT_SECS={self.timeout_secs}")
        if os.environ.get("SKIP_TESTS", "1") != "0" or os.path.isfile(".notests"):
            self.say(f"{CYAN}⏭ Tests skipped{NC}")
            # An explicit skip is not verification; leave pending work intact.
            return
        self.tree_fingerprint_value = self.tree_fingerprint()
        self.attempt_fingerprint_value = self.attempt_fingerprint()

        if self.full == "1":
            self.banner()
            status = self.run_full_override()
            if status == 0 and not self.timed_out and not self.incomplete:
                self.clear_hook_state()
            else:
                self.record_incomplete_attempt()
            return

        if self.previous_attempt_matches():
            self.log_debug(
                "skipped: unchanged since previous incomplete or failed attempt; "
                "retry the reported command explicitly"
            )
            return
        focus = self.collect_focus_files()
        if focus is None:
            self.report_incomplete(
                "Could not discover focused tests; agent may continue"
            )
            self.record_incomplete_attempt()
            return
        if not focus:
            self.log_debug("skipped: no changed code files with focused test support")
            self.clear_hook_state()
            return

        self.banner()
        self.log_debug("Focus files: " + " ".join(focus))
        status = 0
        if self.run_nearest_makefile_tests(focus):
            status = 2
        uncovered = [path for path in focus if path not in self.makefile_covered]
        if uncovered:
            for runner in (
                self.run_python_tests,
                self.run_go_tests,
                self.run_rust_tests,
                self.run_jvm_tests,
                self.run_csharp_tests,
                self.run_javascript_tests,
                self.run_shell_tests,
            ):
                if runner(uncovered):
                    status = 2
        if status == 0 and not self.tests_ran and self.run_package_test_fallback():
            status = 2

        self.say("")
        if status == 0:
            if not self.tests_ran:
                self.incomplete = True
                self.log_info(
                    "unsupported: no targeted tests ran; "
                    "project fallback requires HOOK_PROJECT_FALLBACK=1"
                )
            elif not self.tests_passed and not self.commands_completed:
                self.log_info("skipped: no tests completed")
            elif self.incomplete or self.timed_out:
                self.log_warn(
                    "Focused tests incomplete; not all selected checks completed"
                )
            else:
                self.say(f"{GREEN}✅ Focused tests passed{NC}")
            if not self.timed_out and not self.incomplete:
                self.clear_hook_state()
            else:
                self.record_incomplete_attempt()
                self.log_debug("keeping pending state: checks are incomplete")
        else:
            self.say(
                f"{RED}❌ Focused test command failed "
                f"(advisory; agent may continue){NC}"
            )
            self.record_incomplete_attempt()


def _int_or(value: str | None, default: int) -> int:
    try:
        return int(value) if value is not None else default
    except ValueError:
        return default


def kill_group(pgid: int, sig: int) -> None:
    try:
        os.killpg(pgid, sig)
    except OSError:
        pass


def terminate_group(proc: subprocess.Popen) -> None:
    """TERM the group, wait for it to empty (bounded), then KILL any survivors."""
    kill_group(proc.pid, signal.SIGTERM)
    grace = time.monotonic() + KILL_GRACE_SECS
    while time.monotonic() < grace:
        proc.poll()  # reap the leader so an empty group disappears
        try:
            os.killpg(proc.pid, 0)
        except OSError:
            break
        time.sleep(0.02)
    kill_group(proc.pid, signal.SIGKILL)


def hook_relative_file(root: str, path: str) -> str | None:
    """Canonicalize the parent so absolute paths and ../ aliases cannot select a
    project above the hook cwd, including through directory symlinks."""
    directory = os.path.realpath(dirname(path))
    if not os.path.isdir(directory) or not f"{directory}/".startswith(f"{root}/"):
        return None
    relative_dir = directory[len(root) :].removeprefix("/")
    base = path.rsplit("/", 1)[-1]
    return f"{relative_dir}/{base}" if relative_dir else base


def rust_nearest_manifest(path: str) -> str | None:
    directory = dirname(path)
    while directory not in ("", "/", "."):
        if os.path.isfile(f"{directory}/Cargo.toml"):
            return f"{directory}/Cargo.toml"
        directory = dirname(directory)
    return "Cargo.toml" if os.path.isfile("Cargo.toml") else None


def main() -> int:
    hook = Hook()
    for name in ("SIGTERM", "SIGINT", "SIGHUP"):
        signal.signal(getattr(signal, name), hook.on_signal)
    try:
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass
    try:
        hook.run()
    except Exception as error:
        hook.log_warn(
            f"Test hook internal error ({type(error).__name__}: {error}); "
            "results incomplete, agent may continue"
        )
    hook.finish()
    return 0


if __name__ == "__main__":
    sys.exit(main())
