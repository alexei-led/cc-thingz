# Contributing

## Source of truth

`src/` and the root `agentbundle.json` are the hand-authored build inputs.
An installed compatible Agent Bundler build renders and packages the active
targets; see [Agent Bundler migration status](docs/agentbundler-gaps.md).

```text
src/
├── skills/<name>/SKILL.md          # YAML frontmatter + support files
│   └── .agentbundler/targets/*.json # optional Agent Bundler overlays
├── agents/<name>.md                # portable agent assets
├── .agentbundler/packages/*.json   # package membership and metadata
├── hooks/<name>/                   # typed Agent Bundler hook assets
├── plugins/pi/<asset>/             # declarative Pi-native extension trees
    └── extensions/                 # Pi-native tools and compatibility runner

agentbundle.json                    # Agent Bundler manifest
 dist/                              # generated; do not edit
```

Gemini is retired. Do not add Gemini targets, overlays, manifests, symlinks, or
installation documentation.

## Prerequisites

Use the Bun and Node versions in `.bun-version` and `.node-version` to match CI.

```bash
uv sync --locked --all-groups --extra test
bun install --frozen-lockfile
scripts/setup/install-agbun.sh
agbun package --help # must support deterministic target archives
```

## Build and validation

```bash
make build     # agbun build --root .
make check     # non-mutating agbun check --root .
make validate  # Agent Bundler version, genericity, executable and hook-file checks
make test      # pytest with work stealing and slow-test timings
make test-ts   # Pi extension tests, including generated native-extension sources
make test-shell # Bats hook integration tests (Bats 1.14.0)
make ci        # all local gates
```

See [test organization](tests/README.md) and [performance measurements](docs/testing-performance.md)
for focused commands, fixture isolation, and CI setup reuse. `make ci` runs Python,
Bun, and Bats suites concurrently after the shared validation gates.

`agbun build` owns the complete `dist/` tree. Its output directory is not a
staging area: the command replaces it. Keep the manifest output dedicated.
`agbun check` is the generated-drift gate and exits 2 when output is missing,
changed, extra, non-regular, or symlinked.

## Agent Bundler targets

Active targets in `agentbundle.json`:

- Claude Code
- Codex
- Pi
- GitHub Copilot
- Cursor
- Grok

Packages render under `dist/<target>/<package-id>/`; Codex project agents render
separately at `dist/codex/.codex/agents/*.toml`. Package metadata and membership
come from `src/.agentbundler/packages/*.json`. Add an asset to a package JSON
only when it is canonical source; do not edit generated output.

Repository-root marketplace files and `package.json#pi` are compatibility
wrappers around those target trees. Agent Bundler renders them from
`agentbundle.json#compatibility.rootManifests`; they may only prefix generated
local sources with `dist/<target>` and must not define independent package
membership or copy generated trees. Codex is the fixed-path exception: root
`.codex/agents/*.toml` must byte-match the generated project-agent profiles.
`tests/test_root_compatibility.py` verifies the generated routing contract.

## Agents

A role in `src/agents/` is a capability envelope; skills supply the domain
procedure. Enforcement differs by target:

- Claude: hard `tools:` allowlist. Agents carry no model or routing metadata;
  the session or a configured router selects the model.
- Codex: `sandbox_mode: read-only` on every shipped profile. Agent Bundler does
  not render model or effort fields; package policy excludes `engineer`.
- Pi: sidecar `tools` lists plus body directives; `advisor` and `runner` rely
  on the directive to keep `bash` read-only. Retry and model-switch policy is in
  [docs/pi-extensions.md](docs/pi-extensions.md#models-and-retries).
- Copilot, Cursor, Grok: portable artifacts without a cc-thingz runtime
  envelope.

Role descriptions omit "Use proactively" because the orchestrator pairs a role
with a skill; `runner` keeps it because it is a utility lane.

## Overlays

Add target differences beside the asset:

```text
src/skills/example/.agentbundler/targets/pi.json
src/agents/reviewer.md.agentbundler/targets/claude.json
```

Use Agent Bundler's JSON sidecar fields: `frontmatterPatch`, `bodyPatch`,
`files`, and `deletedFiles`. Use a composition entry in `agentbundle.json` for
target-wide `skillPreamble`.

Skills and hooks render to all six targets unless a `targets:` key or a package
JSON `targets` list restricts them. A skill with no sidecar, such as
`releasing-code`, renders the same body everywhere.

`bodyPatch.mode` is `replace` (whole body) or `sections` (replace one existing,
unique heading path; a missing path fails the build). To add target-only text,
give the base body a short neutral heading and patch it with `sections`. Use
`replace` only for a deliberate full fork, and after `make build` confirm the
rendered `dist/<target>/<package>/skills/<name>/SKILL.md` still has the base
workflow and reference links.

Base `SKILL.md` and `src/agents/*.md` stay vendor-neutral; `make validate`
rejects Claude-only tokens there. Put `$ARGUMENTS`, `AskUserQuestion`,
`TaskCreate`, and `mcp__*` names in `.agentbundler/targets/claude.json`.

Canonical skill frontmatter remains YAML. Agent Bundler accepts it and emits
normalized JSON. Keep values JSON-compatible.

## Known Agent Bundler gaps

The current compatible Agent Bundler tree renders typed hooks, per-agent
sidecars, bundled Pi dependencies, target catalogs, and deterministic release
archives. It does not yet render:

- Codex agent model and reasoning-effort fields;
- a lossless Cursor edit matcher;
- portable Pi notification mapping;
- complete vendor runtime smoke tests.

`src/hooks/UNSUPPORTED.md` records per-target hook boundaries. Pi-native extension trees live under `src/plugins/pi/<asset>/` and
need an `.agentbundler/asset.json` that explicitly lists registered
`piExtensions`. The extension tree also contains unregistered support modules,
the generic Pi compatibility runner. Do not add a custom
compiler or post-build copier.

## Git hooks and CI

`make setup` installs the repository hooks. Pre-commit runs lint/validation and
rebuilds when `src/` or `agentbundle.json` changes. Pre-push runs `make lint`,
`make check`, `make test-fast`, and `make test-ts-fast` — subsets that skip the
slow real-git/worktree/package-install and per-case-subprocess suites, so a
loaded machine can't stall the push long enough to drop the connection. CI
runs the full suite unconditionally on every push to `master`/`main`; on a PR
each job only runs when its path filter matches the changed files. Run
`make ci` for the same full coverage before pushing a feature branch. CI
installs the pinned Agent Bundler release
from `.agentbundler-version` before `make validate`, `make check`, and tests.
The separate scheduled canary checks upstream latest without changing the release
pin. Core runtime smoke dependencies live in `tests/vendor-smoke/package-lock.json`;
update them deliberately and rerun the isolated installation tests.

## Releases

The version section in `CHANGELOG.md` is the single authored source for release
notes. Validate it with the packaged checker, for example:

```bash
python3 src/skills/releasing-code/scripts/release_notes.py check-release \
  --root . --tag v6.13.0 --changelog CHANGELOG.md --budget minor
```

Prepare with `scripts/release/release-tag prepare vX.Y.Z` or
`make release V=X.Y.Z`. Preparation updates version metadata, generated output,
and a blank version section; it does not commit, tag, or push. Write and review the notes,
then commit all release changes. Run
`scripts/release/release-tag finalize vX.Y.Z` or
`make release-finalize V=X.Y.Z` on the clean release commit or its reviewed
merged descendant. Finalization verifies that the latest first-parent changelog
commit contains the release manifests and generated output, validates the
notes and version identity, runs the non-mutating `make check` generated-drift
gate, and creates a local annotated tag; it does not push. It rejects an existing
local or remote tag and never moves one. It does not rerun the full test suite:
the tag-triggered publishing workflow requires full `make ci` and runtime smoke
tests before creating the GitHub release. Local tagging alone is not evidence
that tests passed; run `make ci` during development.

The tag-triggered `.github/workflows/release.yml` is the only GitHub release
publisher for cc-thingz. It validates tag, package-version identity, and notes
before packaging or publication. Its manual `workflow_dispatch` path requires
the existing tag plus an explicit full `notes_source_sha` commit. It reads only
`CHANGELOG.md` from that commit and uses manifests from the tagged release. It
rejects draft and prerelease targets, verifies tag/version and six expected
assets, stores the prior title/body and publication-state flags in a 90-day
workflow artifact linked in the run summary, and permits correction of a wrong
title before verifying the exact tag title, notes, and published state. It
uploads no package files during repair. Do not use
`gh release create` or `gh release edit` for cc-thingz. External publication
still requires explicit user authorization.
