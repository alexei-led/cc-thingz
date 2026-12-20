# Changelog

All notable changes to this Coding Companion suite are documented here.

Format based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/).
This project uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html):
major = breaking config/hook changes, minor = new skills/features, patch = fixes.

## [Unreleased]

## [8.9.0] - 2026-12-20

### Summary

Bug fixes no longer require a new regression test or a full suite run by
default. This release also ends GitHub Copilot support.

### Changes

- `fixing-code` and `improving-tests` reuse existing checks and favor extending
  a case over adding one. Add a test for a plausible failure the suite misses.
  Coverage helps find gaps, not set a quota. TDD is opt-in.
- `reviewing-code` flags concrete risks rather than the absence of new tests.
  Language skills scope checks to the change and the project's requirements.
- Pi and Codex skills no longer repeat platform guidance. The instruction
  linter accepts concise descriptions without a prescribed trigger phrase.
- `documenting-code` checks links and renders diagrams when relevant instead
  of running every helper on every edit.
- Notes-only repairs verify archives against the tagged release's target list,
  so earlier releases can still be repaired.

### Upgrade

- If you use GitHub Copilot, stay on `v8.8.1` or switch to a supported target
  before upgrading. New releases omit the Copilot marketplace and archive.
- Remove direct calls to `documenting-code/scripts/prose-lint.py` before
  upgrading. The helper is no longer shipped, so those calls will fail.

[Changes since v8.8.1](https://github.com/alexei-led/cc-thingz/compare/v8.8.1...v8.9.0)

## [8.8.1] - 2026-12-17

### Fixed

- `shipping-pr` no longer reports success on the first green CI snapshot.
  The watcher requires the same checks to be green in two consecutive polls
  and can require named checks to appear. It retries transient GitHub errors
  within the time limit without counting them toward a pass.

[Changes since v8.8.0](https://github.com/alexei-led/cc-thingz/compare/v8.8.0...v8.8.1)

## [8.8.0] - 2026-12-17

### Added

- `shipping-pr` takes committed work through PR creation or reuse, CI, and
  merge. Its bounded watcher checks the intended PR head and distinguishes
  passing, failing, pending, missing, and unreadable checks. Merge uses the
  repository's policy and the checked commit SHA.

### Changed

- `fixing-code` asks for regression coverage of the inputs and states that
  share the root cause, not just the reported case.
- `committing-code` shows and preserves pre-staged changes unless the user
  included them in the commit.
- `releasing-code` installs the published build and verifies its version when
  the user also requested a local install.

[Changes since v8.7.2](https://github.com/alexei-led/cc-thingz/compare/v8.7.2...v8.8.0)

## [8.7.2] - 2026-12-16

### Fixed

- Git guardrails skip JSON parsing for common non-git commands and bound Git
  cleanup verification to five seconds. A Git timeout blocks cleanup rather
  than allowing an unverified deletion. Host cancellation can still bypass the
  hook under heavy load.
- Pi hook compatibility handles custom-triggered runs without treating them as
  user prompts. The Pi package uses a newer compatible tree-sitter runtime.

[Changes since v8.7.1](https://github.com/alexei-led/cc-thingz/compare/v8.7.1...v8.7.2)

## [8.7.1] - 2026-12-12

### Fixed

- `installation-doctor` no longer reports a skill or plugin as duplicated when
  one location is a symlink to the other, such as a skill that
  `~/.codex/skills` links to `~/.agents/skills`. It now counts copies by
  resolved path, so separate copies on disk are still reported.

[Changes since v8.7.0](https://github.com/alexei-led/cc-thingz/compare/v8.7.0...v8.7.1)

## [8.7.0] - 2026-12-12

### Changed

- The `engineer`, `reviewer`, and `runner` agents, plus the Pi-only `advisor`,
  ship once, in `dev-flow`. Before, up to five packages bundled their own
  copies, so a full Claude Code install listed seven agent entries for three
  agents. If you install `infra-ops`, `programming`, `browser`, or `discovery`
  without `dev-flow`, add `dev-flow` to keep the agents.
- `cleanup-git`: after a fetch failure is fixed, rerun the preview before
  `--apply`, because the stale preview may list the wrong branches.
- `improving-tests`: a TDD slice starts with a test that fails for the expected
  reason before production code changes.
- Skill evals (contributors): `make skill-evals` reads the target, judge, base
  URL, and key variable from `.env`; the command line and environment still
  override it. The summary reports "baseline not run" instead of a 100% lift.
  Assertions grade what an answer proposes, not its wording or ritual steps.
  On the reworded suite, skills lift pass rates from 70.9% to 93.2%.

[Changes since v8.6.1](https://github.com/alexei-led/cc-thingz/compare/v8.6.1...v8.7.0)

## [8.6.1] - 2026-12-12

v8.6.0 was tagged but not published: its release check failed on a test bug
that only shows on Python 3.12. This release publishes the 8.6.0 changes
below with that test fixed, and PR CI now runs the Python suite on 3.12.

### Changed

- Skills and agents carry about 10% less instruction text: duplicated rules,
  fixed report templates, re-verification steps, and advice current models
  follow unprompted are gone. Each skill ends with one completion check of its
  own. Approval rules and safety limits are unchanged.
- Claude Code: 15 skills now load into the main conversation instead of a
  forked subagent, so they see the task's context and can ask questions: the
  eight `writing-*` language skills, `brainstorming-ideas`, `fixing-code`,
  `improving-tests`, `evolving-config`, `operating-infra`,
  `configuring-git-hygiene`, and `committing-code`. They no longer pre-approve
  `Bash`, `Edit`, or `Write`. `reviewing-code` and `using-git-worktrees` still
  fork; a review with no scope covers uncommitted changes, else the branch.
- The `test-runner` Stop hook is a Python 3 standard-library script instead of
  Bash. Runners, environment variables, output, and the always-exit-0 contract
  are unchanged; package-script detection no longer reads `package.json`
  through `node` or `bun`.
- `lint-instructions.py`, now in `writing-skills`, also checks skill `name` and
  `description` limits, thinking and verification rituals, and model version
  pins.
- The Claude Code `runner` agent no longer allows `Bash(find*)`; use Glob.

### Removed

- The `session-start` hook, which only printed the project type, and the
  opt-in `release-guard` hook.
- The `reviewing-instructions` skill, folded into `writing-skills`
  (`references/review.md`). Reviews report pass/fail findings instead of
  weighted 0-10 scores, and `installation-doctor` flags a leftover install.
- The `documenting-code` style reference and its sentence-length, contraction,
  and semicolon lint rules.

### Fixed

- Skill commands that failed as written: an unscoped Maven `-Dtest` failed
  modules without the test (it now passes
  `-Dsurefire.failIfNoSpecifiedTests=false`), the unscoped Gradle `--tests`
  line works only in single-project builds and says so, `helm diff` is named as
  the helm-diff plugin, and `encoding/json/v2` is standard from Go 1.27.
- `check-links.py` reported 0 broken links for a missing path; it now exits 2.
  It and `lint-instructions.py` print usage for `--help` and reject unknown
  flags, including the unused `--model`.
- `cleanup-git` reported a worktree holding only ignored files as dirty; it now
  lists them as `only ignored files: …`. `cleanup-worktree.sh` delegates to it,
  and `cleanup-git.sh --force --branch <name>` removes that one target's
  worktree even with uncommitted or ignored files or an unproven merge.

### Upgrade

- The Stop test runner needs `python3` 3.9 or newer on `PATH`; it no longer
  needs Bash. The first Stop after upgrading may rerun the focused tests once
  because the change fingerprint format changed.
- If you set `HOOK_RELEASE_GUARD=1`, remove it: nothing checks
  `gh release create` or `gh release edit` now.
- If you installed `reviewing-instructions`, uninstall it and use
  `writing-skills`. Point any script or permission rule that calls
  `src/skills/reviewing-instructions/scripts/lint-instructions.py` at
  `src/skills/writing-skills/scripts/lint-instructions.py`.

## [8.6.0] - 2026-12-12

Tagged but not published. Its changes ship in 8.6.1.

## [8.5.0] - 2026-12-11

### Removed

- The `spec-flow` package: the `spec-flow` skill, its `specctl` helper, the
  `.spec/` status report in the SessionStart hook, and the `spec-dev`
  migration hint in `installation-doctor`. v8.4.0 is the last release that
  ships it.

### Upgrade

- If you installed `spec-flow`, uninstall it after upgrading. It has no release
  after v8.4.0, so an installed copy gets no further fixes. To keep using it,
  stay on v8.4.0. Existing `.spec/` directories in your projects are not
  touched.

[Changes since v8.4.0](https://github.com/alexei-led/cc-thingz/compare/v8.4.0...v8.5.0)

## [8.4.0] - 2026-11-29

### Changed

- Shipped agents and skills no longer select a model or effort. Claude Code
  agents use session or router policy; the runner no longer defaults to Haiku.
  Pi agents continue to respect user and project overrides.
- Paid plugin evals require an explicit `PLUGIN_EVAL_JUDGE`. Skill evals accept
  a configurable OpenAI-compatible endpoint and API key environment variable.

### Upgrade

- After updating, review any existing subagent model overrides if agents still
  use a different model from the session. This package does not change user
  settings. Set `PLUGIN_EVAL_JUDGE` before running `make plugin-evals`.

[Changes since v8.3.0](https://github.com/alexei-led/cc-thingz/compare/v8.3.0...v8.4.0)



## [8.3.0] - 2026-11-23


### Changed

- The bundled Stop hook skips automatic tests by default across all targets,
  including Codex. Explicit tests, lint hooks, Git hooks, and CI are unchanged.

### Upgrade

- If you relied on automatic focused tests, opt in after upgrading. In a
  trusted Pi project, set `"automaticTests": true` in `.pi/settings.json`.
  In Claude Code, set `"env": {"SKIP_TESTS": "0"}` in the project's
  `.claude/settings.local.json`. Other targets can pass `SKIP_TESTS=0` to the
  hook. Without an opt-in, the Stop hook does not run tests.

[Changes since v8.2.1](https://github.com/alexei-led/cc-thingz/compare/v8.2.1...v8.3.0)

## [8.2.1] - 2026-11-20

### Fixed

- Notifications in agterm return to the originating session when clicked.
  Enable macOS notifications for agterm; split-pane selection is not supported.

[Changes since v8.2.0](https://github.com/alexei-led/cc-thingz/compare/v8.2.0...v8.2.1)

## [8.2.0] - 2026-11-19

### Changed

- Pi's default Bash gate is blacklist-only. Normal developer commands, unknown
  syntax, pipelines, redirects, and globs no longer require an allowlist.
  Adding an SSH grant does not restrict unrelated commands or other invocations
  of the same executable.
- Allow rules are exact warning exceptions. Explicitly matched user denies and
  configured hook vetoes still take precedence.
- Bounded Tree-sitter Bash/WASM parsing handles shell syntax instead of a
  handwritten quote parser. Managed installs resolve its pinned runtime
  dependencies automatically.

### Fixed

- Quoted Python/Node source, heredoc data, search patterns, and harmless command
  substitutions no longer trigger built-in warnings merely for containing
  dangerous words.
- Recognized local privilege commands, recursive removals, and world-writable
  mode changes still warn through common runners, command chains, and
  redirections. Deny matching distinguishes real redirections from quoted data.
- Real Pi session tests cover direct and nested tool calls, UI and headless
  decisions, hook vetoes, and actual Bash execution against harmless fixtures.

### Security and upgrade

- Reload or restart Pi after updating.
- Do not use allow rules as command-family or destination restrictions.
  Interpreter code, remote effects, and unrecognized shell encodings can perform
  destructive actions without a warning. Use explicit hooks, cloud access
  controls, or OS isolation when enforcement is required.

[Changes since v8.1.1](https://github.com/alexei-led/cc-thingz/compare/v8.1.1...v8.2.0)

## [8.1.1] - 2026-11-19

### Fixed

- Git guardrails allow clean previews and index-only unstaging. Custom block
  patterns remain effective when force-push is allowed.
- File protection permits ordinary credential-related source filenames and
  checks resolved paths and both sides of unified diffs.
- Pi does not prompt for dangerous-looking text in literal display,
  `agtermctl`, or `herdr` commands. Explicit denies and other hooks remain
  effective. Read-only release queries can be piped or chained.

### Changed

- Configure Git and file protections together per checkout in a user-owned
  [hook policy](docs/hook-policy.md). The `evolving-config` skill explains
  the settings and their risks.
- Paid skill evals use a configured target. Set `SKILL_EVAL_TARGET` locally
  or as a repository variable for CI.

[Changes since v8.1.0](https://github.com/alexei-led/cc-thingz/compare/v8.1.0...v8.1.1)

## [8.1.0] - 2026-11-19

### Added

- Pi's Bash permission gate accepts optional literal `Bash(...)` allow and deny
  rules in user or trusted project settings. A constrained `*` matches one
  argument; user denies take precedence and headless allows require an explicit
  setting. Unsupported shell syntax does not match a grant.
- `/permissions` shows active rules and their source. Hook denials remain in
  effect, including when shell syntax cannot be parsed.

### Security

- Permission rules are approval assistance, not a sandbox. Pi's shell
  configuration and later extensions can still affect command execution.
  Arbitrary deletion methods, MCP calls, and non-Bash tools remain outside this
  gate.

[Changes since v8.0.5](https://github.com/alexei-led/cc-thingz/compare/v8.0.5...v8.1.0)

## [8.0.5] - 2026-11-18

### Fixed

- Pi's Git guard no longer starts Python for non-Git shell commands solely
  because the hook identity contains `git`. This reduces unnecessary hook
  work; Git commands still receive the same safety checks.

[Changes since v8.0.4](https://github.com/alexei-led/cc-thingz/compare/v8.0.4...v8.0.5)

## [8.0.4] - 2026-11-13

### Changed

- Instruction reviews no longer infer the model provider from the client. Pi,
  Claude Code, and other clients can use different providers or routers.
- Code review and skill-authoring guidance no longer require a fixed command
  count or report template. Fix guidance allows a contract-evidenced correction
  without an incident repro only when regression coverage is available.

### Verification

- A small paired execution pilot covered fixes, read-only reviews, missing
  evidence, and provider selection. It is not evidence of a general cost or
  quality gain; automatic skill activation and long tasks were not evaluated.

## [8.0.3] - 2026-10-25

### Fixed

- A file type with no installed lint tool is no longer counted as an incomplete
  check. Editing Markdown where no Markdown linter exists stops reporting
  "Style checks incomplete", and the pass line only prints when every selected
  type was checked.
- Pi receives no lint status text from a successful hook. Lint problems,
  timeouts, and genuine gaps still appear; Claude, Codex, Copilot, and Grok keep
  the transcript status lines.
- Pin Agent Bundler v0.7.3, which reports successful-hook stderr as an
  informational Pi notice instead of a warning. Hook failures keep error
  severity.

[Changes since v8.0.2](https://github.com/alexei-led/cc-thingz/compare/v8.0.2...v8.0.3)

## [8.0.2] - 2026-10-24

### Fixed

- Disable shared GitHub Actions tool and dependency caches in CI, the canary,
  and reusable runtime smoke, including release validation. Release checks no
  longer restore cached tool state from earlier Actions runs.
- Pin Agent Bundler v0.7.2, which disables cached Bun executables during its
  release validation. Hook behavior and Pi extension exports are unchanged.

## [8.0.1] - 2026-10-24

First published 8.x release. The v8.0.0 tag was not published after CI validation failed.

### Changed

- Automatic lint and test hooks report findings without blocking edits, agent
  completion, or requesting another model turn. Safety and permission guards
  retain their deny behavior. Explicit commands and CI remain strict.
- Focused Python, Go, and JS checks use their owning project and prepared runtime,
  including uv workspaces and inherited JS workspace configuration. uv does not
  sync or install dependencies.
- Partial, unavailable, zero-test, and unmeasured runs are not reported as verified
  passes. Failed, skipped, and incomplete work stays pending; unchanged failed
  attempts are quiet until inputs or execution settings change.
- Tool execution, environment probes, discovery, and captured output are bounded.
  Cancellation stops nested process groups. Invalid metadata or unavailable
  targets never fall back to linting unrelated files.
- Tracking is scoped by worktree, session, and cwd; parallel edits append
  atomically. Private legacy caches are not reused.
- Pi receives trusted cwd/session metadata and bounded diagnostics without forced
  continuations. Context startup tolerates malformed helper results, and failed
  desktop notifications report their exit status before text fallback.

### Upgrade

1. Before upgrading, add explicit test/lint CI or pre-commit gates if you relied on
   automatic hooks to enforce quality. Hook findings no longer stop agents.
2. Reload or restart sessions after updating the package so cached hook paths and
   extensions are refreshed.
3. After repairing an external environment without code edits, retry the reported
   command directly or set `TEST_RUNNER_FULL=1` for an explicit full check.

[Changes since v7.0.0](https://github.com/alexei-led/cc-thingz/compare/v7.0.0...v8.0.1)

## [8.0.0] - 2026-10-23

Not published. Changes are included in 8.0.1.

## [7.0.0] - 2026-10-21

### Removed

- Removed `skill-enforcer` and its keyword-routing evaluator. Skill selection
  now relies on the host's native catalog.
- Removed Pi's `todo` / `/todos`, fixed-schema `structured_output` example,
  and bundled ccgram, desktop-notification, and Revdiff plan-review defaults.
  The generic hook runner and user-configured hooks remain available.

### Changed

- Pi skips unused hook payload construction and collects bounded output chunks
  without repeatedly copying the accumulated output.
- Smart-lint parses each event once and prefers project Python tooling over
  system tools, including adopted Black over an unrelated global Ruff.
- Focused Python and Bun test discovery reuses candidate lists instead of
  repeatedly scanning test roots.
- Specialized skills retain defect evidence, review rubrics, and test-design
  guidance; the optional coding-posture plugin owns general coding procedure.
  Brainstorming explicitly requires approval before implementation or file edits.
- Added a repository command that reports isolated hook startup timings as JSON.

### Fixed

- Invalid file-protector configuration shapes fall back to default patterns
  instead of crashing before sensitive-path checks.
- Successful test commands no longer wait for their watchdog's timeout.
  Timed-out commands retain forced cleanup of surviving descendants.
- Smart-lint preserves real `a/` and `b/` directories when reading file paths
  and patch headers.

### Upgrade

1. Before upgrading, remove explicit references to retired hook/tool paths;
   those files and tool registrations will no longer exist.
2. Record outstanding cc-thingz todos before upgrading. Use pi-tasks afterward
   if you need task tracking; saved session entries are not migrated or deleted.
3. Configure personal messaging, notification, and plan-review integrations at
   user scope before upgrading if you depend on them. Pi no longer invokes
   bundled integrations automatically. Replace the fixed-schema output example
   with your caller's output contract.
4. Restart the agent after updating. Plan-exec needs native pi-subagents, not
   Bridge; preserve Bridge while another consumer or unresolved operation needs it.

## [6.20.5] - 2026-10-21

### Changed

- `file-protector` warns instead of blocking edits to `.env`, `.env.*`, and
  `.envrc`. Keys, certificates, SSH material, credentials, passwords, and
  tokens still block. A new `warnPatterns` config key replaces the default
  warn list.
- `git-guardrails` accepts `cleanup_policy: "relaxed"` in
  `~/.claude/hook-config.json`. Cleanup then skips merge proof for
  `branch -D` and `worktree remove --force`, while protected branches, the
  current or locked worktrees, `reset --hard`, `clean --force`, and
  `push --force` stay blocked.
- Bulk cleanup prunes worktree registrations whose directory is gone and
  removes merged detached worktrees, so a stale entry no longer keeps its
  branch.

### Fixed

- The guard now accepts an approved removal of a detached worktree; it
  treated every detached worktree as unverifiable.
- `git branch -q -D <name>` parses as a deletion instead of an unparseable
  target.

### Upgrade

Relaxed cleanup discards uncommitted files in removed worktrees without a
prompt. Leave `cleanup_policy` unset for the previous behaviour.

## [6.20.4] - 2026-10-21

### Changed

- `researching-web`, `looking-up-docs`, `evolving-config`, and
  `brainstorming-ideas` prefer the built-in `WebSearch` and `WebFetch` tools and
  no longer request `mcp__perplexity-ask__perplexity_ask`. Their Claude overlays
  ask for whatever search or deep-research tool the runtime provides instead of
  naming a provider.
- The `skill-enforcer` hook no longer routes the word "perplexity" to
  `researching-web`.

### Upgrade

No repository setting enables a replacement provider. If you relied on
Perplexity through these skills, supply your own web search backend; the
built-in tools cover the default path.

## [6.20.3] - 2026-10-10

### Added

- Claude agents `engineer`, `reviewer`, and `runner` set `modelRouting: auto`,
  so a model router such as claude-router 1.9.0+ can choose their model at
  spawn. Without a router, Claude Code ignores the key and each agent keeps
  its `model` (`runner` stays on `haiku`).

## [6.20.2] - 2026-10-05

Includes the test and CI improvements from the unpublished 6.20.1 release.

### Changed

- Tests reuse isolated Git fixtures and run parser matrices in-process.
  Work stealing balances Python tests. Build-idempotence checks no longer
  rewrite files while other tests read them.
- CI reuses setup across related checks and runs Python, Bun, and Bats suites
  concurrently. External Actions use current stable releases pinned by commit.

### Fixed

- CI pins Bats 1.14.0. Nested Bats fixtures no longer appear as extra tests
  under older preprocessors.

- CI now executes all 160 existing Bats cases instead of only linting them.
- Shell formatter tests no longer depend on host-installed tools. Permission
  tests cover empty input, and plan tests assert exact extracted items.

### Upgrade

Contributors need Bats 1.14.0 installed before running `make ci` locally.
See [test commands and isolation](tests/README.md) and
[measured timings](docs/testing-performance.md).

[Full Changelog](https://github.com/alexei-led/cc-thingz/compare/v6.20.0...v6.20.2)

## [6.20.1] - 2026-10-05

Unpublished release preparation. CI rejected the older Bats runner.
Superseded by 6.20.2; the original tag remains unchanged.

## [6.20.0] - 2026-10-05

### Added

- `writing-style` in `dev-flow` for concise commit messages, PR/MR descriptions,
  issues, and review comments. It removes boilerplate while preserving context,
  risks, uncertainty, and required templates.

### Changed

- Documentation and AI-instruction skills now make actors, conditions, and
  terminology explicit. Shorter wording must preserve the original meaning.
- Documentation visuals must suit the publishing platform. Use supported
  diagrams or images when they explain faster than text, otherwise lists or tables.
- Release notes lead with changed behavior rather than praise or process narration.

[Full Changelog](https://github.com/alexei-led/cc-thingz/compare/v6.19.1...v6.20.0)

## [6.19.1] - 2026-10-05

This release includes the previously unpublished 6.19.0 cleanup changes.

Git cleanup runs verified safe removals without repeated prompts. For an
exception, the agent explains the loss and executes after scoped consent.

### Added

- Command-local cleanup consent pinned to the target's full commit OID. It
  permits a specifically approved branch/worktree deletion, not reset, clean,
  force-push, protected branches, or lock overrides.
- Offline squash-patch detection in both cleanup scripts, alongside Git ancestry
  and GitHub PR verification. PR evidence checks the base, merged head, and
  reachable merge commit, including conflict-resolved squash merges.
- Target selection with `cleanup-git.sh --branch <name>`.

### Fixed

- Local release finalization checks notes, versions, generated drift, and tag
  availability without rerunning the full test suite. Full CI and runtime smoke
  tests remain required before the publishing workflow creates the release.
- Cleanup prefers fetched remote integration refs over stale local branches.
- Ordinary worktree removal followed by deletion of its merged branch passes
  the guardrail without requiring a force-remove workaround.
- Automatic cleanup preserves ignored and untracked files as well as tracked
  changes. Locked or uncertain objects stay without stopping safe removals.
- Guardrails recognize split branch force-delete flags, lease/mirror force
  pushes, and shell commands with options before `-c`.

### Upgrade

Before running existing cleanup automation after upgrading, add
`--branch <name>` to any `cleanup-git.sh --force` invocation; unscoped force
sweeps are now refused. Explicit safe-cleanup requests no longer need a second
approval. Consent markers are agent attestations, not authenticated user grants
or file snapshots; agents must recheck at-risk files before executing.
See [cleanup policy](docs/git-cleanup.md).

[Full Changelog](https://github.com/alexei-led/cc-thingz/compare/v6.18.1...v6.19.1)

## [6.19.0] - 2026-10-05

Unpublished release preparation, superseded by 6.19.1.

## [6.18.1] - 2026-10-04

### Fixed

- Pi skill guidance no longer assumes an optional context-pruning extension is
  installed. Required instruction files can be read directly or through native
  Code Mode; output-protection checks apply only when a pruning extension is
  installed.

## [6.18.0] - 2026-10-04

Pi questions now use native dialogs, and idle notifications wait until work
has settled. The Pi integration is tested against 1.0.2.

### Fixed

- The Bash permission heuristic recognizes `rm -fr`, split recursive flags,
  `-R`, and `--recursive` without confusing flag-prefix lookalikes. It is
  still a warning heuristic, not a sandbox.
- Single-choice questions work in RPC through native `select`. Free text and
  multiple selections use native input; labels, machine values, custom answers,
  deduplication, and cancellation are preserved.
- Idle notifications use `agent_settled`; Stop hooks remain on `agent_end`.
  Compaction hooks receive the actual `manual`, `threshold`, or `overflow` reason.
- Async SessionEnd hooks no longer block shutdown. A detached Node supervisor
  bounds their lifetime and cleans up descendants.

### Changed

- `ask_user_question` is model-only, stays direct in Code Mode-only sessions,
  and returns answer JSON in model-facing text as well as `details`.
- Pi guidance distinguishes callable tools, durable workflows, and output
  protection. Documentation and review references load only for the relevant branch.

### Upgrade

Before upgrading, use Pi 1.0.2 or newer within 1.x; earlier hosts are unsupported.
Keep `node` on `PATH` for async SessionEnd hooks, or those hooks log an error and
skip. Call `ask_user_question` directly rather than from Code Mode. Consumers of
its display text must now parse answer JSON. Reload or restart Pi after updating.

## [6.17.0] - 2026-09-30

Skill evals gain a second, agentic harness (`claude plugin eval`: real tool
use, with/without-plugin delta) alongside the existing single-turn one,
piloted on `using-git-worktrees`.

### Fixed

- `using-git-worktrees` now fires for "remove this worktree and its branch"
  cleanup requests, not just creation — the routing description previously
  never mentioned removal, even though the skill has a full cleanup section.

### Added

- `claude plugin eval` agentic eval harness: `scripts/evals/prepare-plugin-evals.py`,
  `make plugin-evals[-prepare]`. Piloted on `using-git-worktrees` (4 cases);
  see `docs/skill-evals.md` for the harness layout and the pilot's
  with/without results.

## [6.16.0] - 2026-09-30

git-guardrails closes two bypasses, and smart-lint and test-runner stop
hanging or blocking on unrelated files. Every skill now has an eval.

### Fixed

- `git-guardrails` blocks destructive git spelled in another case
  (`GIT reset --hard`, `/usr/bin/GIT`), which macOS runs as the real git,
  and behind ANSI-C quoting (`$'git' reset --hard`).
- `smart-lint` skips edits to files outside the project instead of
  blocking them with errors from unrelated files; those edits take under a
  second instead of up to a minute.
- `smart-lint` stops each linter after 30 s
  (`SMART_LINT_CMD_TIMEOUT_SECONDS`) and the hook after 100 s, including
  child processes. A timeout is reported, not blocked. Both fixes need
  python3; without it, smart-lint behaves as before.
- `test-runner` stops rerunning the same tests on every Stop, still tests
  files changed by shell commands, and ends a hung run after 90 s
  (`TEST_RUNNER_TIMEOUT_SECS`) instead of hitting the hook timeout.

### Changed

- `brainstorming-ideas`: grill mode starts with the riskiest step of a
  plan and asks one question at a time.
- `operating-infra`: overlapping confirmation rules merged, every apply,
  rollback, and authorization rule kept. A background run never applies.
- `writing-csharp`, `writing-java-kotlin`: focused on rules models miss:
  check the language version first, ask before toolchain changes, and keep
  ORM entities out of APIs. Java and Kotlin also ask before preview
  features.
- `evolving-config` covers Pi's built-in MCP (v0.99+): server config
  files, secrets, `codemode` exposure, project trust, and servers that
  extensions register.
- Skill evals cover all 27 skills (106 cases).
- The pre-push hook runs a fast subset (about 30 s). Run `make ci` for
  the full suite.

### Removed

- The Codex `advisor` agent profile; it remains for Pi. Codex users can
  delete a leftover `~/.codex/agents/advisor.toml`.

## [6.15.0] - 2026-09-29

Hooks now stay out of the way: faster, with fewer false blocks. The skill set
shrinks to 27 skills based on 30 days of usage.

### Fixed

- `git-guardrails` no longer blocks ordinary commands. Examples:
  `--ff-only` in a later command on the same line, `-f` inside a path such as
  `../fix-foo`, and git text inside commit messages or heredocs. It now checks
  each git command's arguments instead of matching patterns against the text.
- `git-guardrails` runs in about 30 ms for non-git commands and about 80 ms
  for git commands. It used to take 150–300 ms, and seconds under load, and
  it often hit its 10 s timeout, which let the command through unchecked.
- `git-guardrails` catches destructive git commands behind wrappers
  (`nice`, `timeout`, `nohup`, `eval`, `exec`), in subshells, with a quoted
  or escaped `git`, and with combined flags such as `branch -fd` and
  `push -fu`.
- `skill-enforcer` no longer delays prompts or hits the 15 s
  UserPromptSubmit timeout. It runs as one Python process in about 30 ms,
  with a 3 s timeout.
- `session-start` finishes within its timeout on spec-flow projects under
  load.

### Changed

- `git-guardrails` allows cleanup of merged work after `cd <repo> &&`,
  the same as with `git -C`.
- `operating-infra` now handles deploy, apply, and rollout for Terraform,
  Helm, Kustomize, and kubectl. It has an explicit gate: validate, show the
  plan or diff, confirm, apply, verify. In Claude, invoke it with
  `/operating-infra --dry-run` or `--apply <environment>`.
- Deploy, apply, and rollout prompts now suggest `operating-infra`.

### Removed

- `deploying-infra`. Use `operating-infra`.
- `refactoring-code`, which saw little use.
- The `notify-grok` hook.

## [6.14.2] - 2026-09-29

### Fixed

- Codex hooks that fail with `hook exited with code 127`, or file edits denied
  with `can't open file .../hook.py`, come from sessions started before a
  plugin update: Codex keeps the old plugin directory, which the update
  deleted. Restart those sessions. The installation doctor now reports missing
  hook files in its `hook-files` check.

### Changed

- `make validate` checks every generated hook config for all targets: known
  events, valid matchers and timeouts, the right plugin-root variable, and
  referenced files that exist. Tests also run each generated hook command from
  its plugin root.
- `make test` runs in parallel, and CI runs tests when only `dist/` changes.

## [6.14.1] - 2026-09-29

### Fixed

- `deploying-infra` describes the full deploy workflow when asked how to
  proceed, instead of a blocked status report. Safety gates are unchanged.
- `configuring-git-hygiene` gives the whole hooks, Gitleaks, or `.gitignore`
  plan in one answer, with repo inspection as the first step.
- `writing-rust` again covers `Result` for validation, focused then full Cargo
  checks, nextest doctests, and behavior tests through the public API.

## [6.14.0] - 2026-09-28

Skills, agents, and hooks are rewritten for current frontier models: about half
the instruction text, with outcomes and done criteria instead of step scripts.

### Upgrade

- `sequential-thinking` is removed. Current models reason natively; ask for a
  structured comparison directly, or use `brainstorming-ideas`.
- `playwright-skill` is merged into `browser-automation`. Its scripts moved to
  `browser-automation/scripts/`. Playwright is now 1.63.0 and needs Node 22+.

### Fixed

- On Claude, `reviewing-code`, `fixing-code`, `improving-tests`,
  `brainstorming-ideas`, `reviewing-instructions`, `researching-web`,
  `evolving-config`, and `browser-automation` again ship their full workflow and
  reference links. Pi `refactoring-code` does too.

### Changed

- `git-guardrails` lets agents delete branches and force-remove worktrees whose
  work is already merged into origin's default branch, squash merges included.
  Unmerged, dirty, locked, or unverifiable cleanup stays blocked.
- Claude `engineer` and `reviewer` inherit the session model.
- `reviewing-instructions` and `writing-skills` score and teach outcome-first,
  portable instructions.
- `operating-infra` owns infrastructure review gates. GitHub Actions guidance
  requires SHA-pinned external actions and remote reusable workflows.
- Skill evals default to `gpt-6-luna`.

## [6.13.0] - 2026-09-24

Release preparation, notes, and publication now follow one reviewed process.

### Upgrade

- Maintainers: replace `release-tag vX.Y.Z` with
  `scripts/release/release-tag prepare vX.Y.Z`. Review and commit the prepared
  files, then run `scripts/release/release-tag finalize vX.Y.Z`. Preparation no
  longer commits or creates a tag. Neither command pushes.
- Use `releasing-code` for release notes instead of `documenting-code`.

### Added

- `releasing-code` owns release preparation, publication, and notes-only repair.
  English and Russian release requests now receive the matching skill suggestion.
- Optional `release-guard` checks direct GitHub release writes. Enable it with
  `HOOK_RELEASE_GUARD=1`; it remains off by default. Enabled checks require
  Python 3.11+. A disabled guard does not require Python.
- Notes-only repair accepts a committed correction for an existing stable release,
  saves its previous title and body in a 90-day backup, and preserves its assets
  and tag. Drafts and prereleases are rejected.

### Changed

- Release notes come from the committed changelog. Checks reject placeholder-only
  notes and mismatches between the tag and package versions before publication.
- GitHub releases use the exact tag as their title. Third-party release actions
  are pinned to verified commit SHAs.

## [6.12.0] - 2026-09-24

### Added

- `documenting-code` has two modes: Update, for docs that a code change made
  stale, and Overhaul, for a doc set that must become clear, visual, and
  consistent with the code. Each mode has a clear finish line.
- New references for human docs: `doc-set.md` (roles of each doc and a fact
  ownership map), `claims.md` (checks against the source and fair baselines for
  measured claims), `visuals.md` (diagram choice, named layout faults, render
  checks, charts), `style.md` (plain-language rules), and `release-notes.md`.
- Bundled gate scripts: `check-links.py` (relative links and GitHub anchors),
  `render-mermaid.sh` (renders each Mermaid block for visual review), and
  `prose-lint.py` (advisory plain-language lint), with example diagrams under
  `assets/examples/`.
- Routing fixtures, hook tests, and behavior evals for doc writing.

### Changed

- The Claude Code `documenting-code` skill runs in the main conversation. It
  no longer runs in a forked context, so it keeps the discussion that shapes
  the docs.

### Fixed

- Prompts about writing docs ("make all docs easier to read", "rewrite the
  architecture document") no longer suggest `looking-up-docs`. The hook
  suggests `documenting-code` for them, also in Russian.
- The pre-push hook clears the git environment before it runs the tests. A
  push from a linked worktree no longer fails the tests that create their own
  git repositories.

## [6.11.2] - 2026-09-15

### Fixed

- Aligned Pi instructions and config-audit guidance with current pi-subagents behavior:
  one model per launch, explicit new-run retries after checking partial work,
  and native async completion notifications instead of the old `wait` guidance.
- Updated standalone pi-subagents compatibility smoke tests to use the current unversioned package spec.

## [6.11.1] - 2026-09-14

### Changed

- Synchronized patch version metadata across all supported target distributions.

## [6.11.0] - 2026-09-14

### Added

- Added JS/TS root discovery to the shared tooling resolver so projects using
  `test/`, `extensions/`, or other top-level source roots do not receive checks
  for missing `src/` or `tests/` paths.
- Documented real-project smoke validation for the modern tooling fallback
  chains.

### Fixed

- Prevented the JS/TS helper from passing nonexistent hard-coded directories to
  Biome, Oxlint, or Oxfmt.

## [6.10.0] - 2026-09-14

### Added

- Added automatic Oxfmt, Biome, and Oxlint selection for JavaScript and
  TypeScript hooks, with Prettier and ESLint fallbacks.
- Added `scripts/tooling/js-tools.sh` for consistent JS/TS selection in `make fmt`
  and `make lint`.

### Changed

- JS/TS tooling now respects project configuration and package declarations
  before using the fastest compatible tool available on the machine.
- Pre-push now runs the full lint/type-check gate before build and tests.
- Updated language skills and runtime documentation with the modern fallback
  policy.

### Fixed

- Extended smart-lint detection to modern JavaScript module extensions and
  corrected formatter status tracking for YAML, JSON, and Terraform.

## [6.9.5] - 2026-09-13

### Fixed

- Disambiguated the packaged Pi reviewer from the built-in reviewer and updated
  the Pi workflow prompts to use canonical agent names and `workflowScript`.
- Removed the legacy Pi agent symlink path now that package-provided agents are
  discovered through `pi.subagents.agents`.

## [6.9.3] - 2026-09-10

### Fixed

- Added project-local file-protector exclusions in `.claude/file-protector.json`.
  Projects can exempt narrowly matched source paths without changing the global
  sensitive-file defaults or other projects' protections.

## [6.9.2] - 2026-09-09

### Fixed

- Prevented malformed or failed `todo` tool results from crashing Pi's renderer
  or overwriting valid todo state during session reconstruction.

## [6.9.1] - 2026-09-08

### Fixed

- Shipped installation diagnostics as the discoverable `installation-doctor`
  skill in `discovery`, including its implementation and catalog. Installed
  plugins no longer require a cc-thingz checkout to run the doctor.
- Kept `make doctor` as a thin wrapper around the same packaged implementation,
  and added relocated-release tests for all six targets.

## [6.9.0] - 2026-09-08

### Added

- Read-only installation doctor with plugin/version/duplicate diagnostics and
  explicit verification outcomes; migration guidance for retired packages.
- Mandatory core runtime smoke jobs, pinned compiler installation, and a separate
  upstream compiler canary.
- Offline skill-routing experiments and explicit eval fixture migration/coverage.

### Fixed

- Preserved smart-lint JSON input, project cwd, changed files, and session identity
  through native and Pi adapters, including large edit payloads.
- Closed common plan-mode, git global-option, and patch-rename guard gaps; hook
  cancellation now cleans up POSIX process groups and bounds captured output.
- Repaired eval preparation CLI, restored migrated scenarios, protected output
  ownership, and corrected CI report artifacts.
- Made reviewer instructions portable without granting write access; specctl now
  enforces task dependencies and preserves resumed session state.
- Made worktree setup honor lockfiles/uv and browser helpers use immutable plugin
  assets, explicit browser setup, and sandboxed Chromium by default.
- Corrected Go version gates and made BigQuery cost checks explicit and noninteractive.

### Changed

- Session start no longer removes global user artifacts. Full-project lint/test
  fallback and the Pi structured-output demonstration require explicit opt-in.
- Skill instructions retain existing authorization and bind deployment review to
  the exact artifact and destination; sequential-thinking requires explicit intent.
- Tightened measured false skill suggestions while preserving the existing router
  by default. See `docs/runtime-reliability.md` for upgrade settings and limits.

## [6.8.13] - 2026-09-08

### Fixed

- Restored the configured `alexei-led-cc-thingz` marketplace identity in generated manifests so Codex marketplace upgrades succeed.

## [6.8.12] - 2026-07-19

### Fixed

- Allowed a clean revdiff plan review to proceed after the user selected
  execution instead of re-entering plan mode indefinitely.
- Preserved revdiff's previous-revision marker so repeated plan reviews show the
  revision diff and annotations continue to drive plan rework.

## [6.8.11] - 2026-07-19

### Fixed

- Stopped declaring Claude's standard `hooks/hooks.json` in plugin manifests;
  Claude auto-loads that path and rejected the duplicate registration.

## [6.8.10] - 2026-07-19

### Fixed

- Synchronized `bun.lock` with the removal of the bundled Pi runtime so frozen
  dependency installation succeeds in release CI.

## [6.8.9] - 2026-07-19

### Fixed

- Stopped bundling and registering the third-party `pi-subagents` extension in
  the Pi package; packaged agents now use a separately installed runtime.
- Removed the obsolete bundled runtime dependency closure and root npm policy.

## [6.8.8] - 2026-07-19

### Fixed

- Restored release-note generation by passing the current script's required tag
  and repository arguments from the release workflow.

## [6.8.7] - 2026-07-18

### Fixed

- Restored repository-root Git and local-path discovery with vendor marketplace
  wrappers that route to the generated `dist/<target>` package roots.
- Restored Pi Git installation through a merged root manifest and production
  `pi-subagents` dependency, with isolated local and Git loader tests.
- Documented the Claude/Grok root-marker collision, Codex project-agent profile
  boundary, and the required build step before packaging Pi dependencies.

## [6.8.6] - 2026-07-17

### Fixed

- Built generated Pi bundled dependencies before packaging release archives on clean runners.

## [6.8.5] - 2026-07-17

### Fixed

- Resolved the local Bun markdownlint binary through bunx in the release validation path.

## [6.8.4] - 2026-07-17

### Fixed

- Declared markdownlint-cli2 as a Bun development dependency for clean release runners.

## [6.8.3] - 2026-07-17

### Fixed

- Installed ShellCheck and shfmt on release runners before running the full validation suite.

## [6.8.2] - 2026-07-17

### Fixed

- Declared Ruff as a Python development dependency so clean release runners can execute the full validation suite.

## [6.8.1] - 2026-07-17

### Fixed

- Fixed release runners missing Python development tools by synchronizing all uv dependency groups before validation and publishing.
- Fixed the release tag script leaving `uv.lock` at the prior project version.

## [6.8.0] - 2026-07-17

### Added

- Added Agent Bundler as the sole package compiler for Claude Code, Codex CLI, Copilot, Cursor, Grok, and Pi, with target-native release archives.
- Added generated Codex project agent profiles and restored target-specific agent metadata.
- Added bundled Pi native extensions for prompts, structured output, todos, plan-mode review, permission confirmation, and compatibility hooks.

### Changed

- Replaced custom compile, manifest, overlay, and post-processing scripts with declarative Agent Bundler package, hook, agent, and native-resource assets.
- Retired Gemini exports; supported targets are Claude Code, Codex CLI, Copilot, Cursor, Grok, and Pi.
- Release CI now packages and attaches one native archive per supported target.

### Fixed

- Restored target-specific guards, smart-lint, notifications, ccgram lifecycle hooks, and Pi compatibility behavior without duplicate portable-hook dispatch.
- Made generated-output CI checks work from clean checkouts and provisioned Bun for Python hook tests that exercise the generated Pi runtime.

## [6.7.0] - 2026-07-08

### Fixed

- Excluded the `engineer` agent from Codex via `targets:` — a mutator role is inoperable under Codex's read-only sandbox; `dist/codex/agents/engineer.toml` is no longer emitted.
- Created the missing `scripts/build/preambles/platform.md` so Codex and Gemini skills receive their documented platform preamble; a configured-but-missing preamble now fails the build loudly instead of being silently skipped.
- Restored base-content sections that Claude overlays were silently replacing: brainstorming-ideas failure-handling cases and the evolving-config thin-router audit step.
- Added `Task` to the reviewing-instructions Claude tool allowlist so its documented parallel-review workflow is reachable.
- Genericized vendor-specific tool names (`GitNexus`, `codegraph`, capital-B `Bash`, MCP server name-drop) in shared skill bases that compile to all targets.
- Made `scripts/release/release-tag` portable across BSD/GNU sed and added missing-version-file validation.
- Hardened hooks: git-guardrails skips invalid custom block patterns with a warning; skill-enforcer no longer feeds raw JSON into prompt matching; smart-lint verifies and executes the same project-config bytes (TOCTOU) and replaces bash-4-only globstar with `find`; worktree-remove passes paths to awk via `ENVIRON`; session-start git calls get a timeout; test-runner JVM test discovery is depth-bounded; smart-lint and test-runner hook timeouts raised to 120s.
- Build/validate hardening: `validate_genericity.py` now catches `$1`–`$9` positional substitutions; plugin names are validated against path-unsafe characters; overlay parsing accepts GFM longer closing fences; missing `SKILL.md` fails with a named error; missing marketplace `owner` warns at generation time; markdownlint no longer scans `.pi-subagents/` artifacts.
- Frontmatter consistency: writing-* Claude skills gained `Edit`/`Write`/`LS`; refactoring-code gained `Edit` as a fallback to the MCP editor; looking-up-docs is now user-invocable; spec-flow no longer pins `model: sonnet`; the Gemini reviewer allowlist gained `list_directory`.
- Removed the stale `docs/instruction-lint-rules.md` entry from the CONTRIBUTING repository layout.

## [6.6.2] - 2026-07-05

### Fixed

- Fixed Pi skill guidance treating the visible tool set as static; the Pi preamble now tells models to use installed extension tools by their exact names and to prefer Task* over the bundled `todo` fallback.
- Fixed Pi task/automation guidance lagging behind common third-party extensions: docs and generated Pi skills now point models toward `@tintinweb/pi-tasks` for Task* tracking and `@trevonistrevon/pi-loop` for `MonitorCreate` and `LoopCreate` background or scheduled work when those tools are installed.

## [6.6.1] - 2026-07-05

### Fixed

- Fixed Pi hook-runner advertising a fake `SubagentStart` event from top-level `agent_start`; Pi now treats `SubagentStart`/`SubagentStop` as compatibility-only keys until the runtime exposes real subagent lifecycle events.
- Fixed bundled Pi external hook defaults registering dead `SubagentStart`/`SubagentStop` handlers for `ccgram hook`.
- Fixed the `documenting-code` Pi skill still telling models to use a generic `Agent`; it now says `read-only subagent`.

## [6.6.0] - 2026-07-05

### Added

- Exposed Pi agents through `package.json` `pi.subagents.agents` so `pi-subagents` can discover cc-thingz agents from the installed package without a manual `~/.pi/agent/agents` symlink.

### Changed

- Package-qualified Pi agent runtime names to avoid collisions with `pi-subagents` builtins: `cc-thingz.advisor`, `cc-thingz.engineer`, `cc-thingz.reviewer`, and `cc-thingz.runner`.
- Updated Pi install/docs guidance to use the current `pi-subagents` package, tool names, and config path.

### Fixed

- Fixed generated Pi skills still telling models to use stale delegation tools; the Pi preamble now points to `subagent` and `wait`.
- Fixed `test-runner` running a git-diff fallback inside read-only subagent children with no hook state; subagent children now skip that fallback instead of running unrelated focused tests.

## [6.5.0] - 2026-07-02

### Fixed

- Fixed `apply_mirror`'s overlay H1 merge treating a matched anchor with both intro content and nested children as a full-subtree swap, which silently dropped every unmentioned base subsection (`fixing-code`, `brainstorming-ideas`, `documenting-code`, and others); merges are now recursive by default and only replace anchor content the overlay actually provides.
- Fixed `session-start`'s cleanup fork inheriting the parent's stdout pipe and the pi hook-runner's `execFile` timeout sending a `SIGTERM` a trapping child could ignore forever, either of which could hang a hook caller past its timeout.
- Fixed `cleanup-git`/`cleanup-worktree` force-deleting a branch or worktree on an unverified `gh pr view --json state` MERGED report; both scripts now confirm the PR's head commit is a reachable ancestor before auto-cleaning.
- Fixed spec-flow's `specctl` frontmatter round-trip: scalar values containing a lone leading or trailing quote, or a space-hash (`#`) sequence, were either comment-truncated or corrupted by an asymmetric quote/strip pair across repeated load-then-save cycles; quoting and unquoting are now symmetric, list items are quoted the same as scalars, and unquoted parsing only strips matched quote pairs instead of blind-stripping.
- Fixed `bq-cost-check`'s dry-run fallback parser matching the first purely-numeric token anywhere in `bq` output (risking a falsely low cost estimate that skips the confirmation gate); it now anchors on the literal `process N bytes` sentence and fails loudly on a parse mismatch.
- Fixed a `/todos` slash-command collision between plan-mode and the todo extension (plan-mode now registers `/plan-todos`) and hardened the pi hook-runner's synthetic-invoke bridge to fail open with the non-blocking default, rather than hang, when its dispatch throws before responding.
- Fixed `smart-lint` auto-sourcing a project-root `.claude-hooks-config.sh` with no trust check; it now requires the file's content hash to be present in a local allowlist.
- Fixed `git-guardrails` failing to detect dangerous git commands wrapped as `bash -c '...'`; it now unwraps one level of `bash|sh|zsh|dash -c` and re-checks the inner command against the same patterns.
- Fixed the test-runner's `TESTS_RAN` flag suppressing every language runner for unrelated focus files outside any Makefile-covered directory; Makefile coverage is now tracked per file.
- Fixed `notify/hook.sh` erroring on every call when `jq` is missing (now falls back to a generic notification) and `file-protector/hook.py` crashing on one bad user-supplied regex in `~/.claude/hook-config.json` (now skips just that pattern and keeps enforcing the rest).
- Fixed eight instruction/config gaps flagged in review: missing `claude/frontmatter.yaml` for `writing-java-kotlin` and `reviewing-instructions`, dead `spec`/`planning:make` routing in `reviewer/AGENT.md` and `AGENTS.md`, an unpinned reviewer codex effort, a machine-specific brew/JDK block in `writing-java-kotlin`'s linting reference, a missing `writing-python` linting reference, missing failure-handling guidance in `runner/AGENT.md`, and `refactoring-code`'s pi `body.md` replacing instead of mirror-merging onto the base skill.

## [6.4.0] - 2026-07-01

### Added

- Added a new `runner` utility agent for cheap read-only bounded tasks across Claude Code, Codex, Gemini, and Pi. `runner` handles file lookup, grep/glob, `git status/log/show/diff`, file reads, log summaries, and focused shell inspection, then escalates back to `engineer`, `reviewer`, or `advisor` when the task stops being cheap or obvious.

### Changed

- Expanded the `discovery` plugin to ship `runner` and refreshed the generated marketplace/plugin manifests and per-target exports.
- Documented the `runner` pattern and light-model routing guidance in `AGENTS.md` and `README.md`.

## [6.3.0] - 2026-07-01

## [6.2.2] - 2026-06-30

### Fixed

- `discovery` now exposes `engineer` so skill authoring and approved agent-config fixes have a mutating role.
- Clarified `src/plugins/*/plugin.yaml` ownership: plugin manifests route to `evolving-config`, while `reviewing-instructions` scores only agent-facing markdown/prompt files and keeps scored evidence on clean results.
- Split GitHub Actions routing between workflow/job/permissions semantics (`operating-infra`) and `run:` shell bodies (`writing-shell`).
- Tightened exact docs lookup versus current-state/release research routing between `looking-up-docs` and `researching-web`.
- Added `Verification:` to read-only `writing-skills` proposals and current-plugin eval fixtures for the routing blockers.
- Updated `docs/skill-evals.md` to match the current plugin/skill layout and built eval-prep path.

## [6.2.1] - 2026-06-30

### Changed

- `reviewing-instructions` now asks for clarification before omitted-scope discovery expands beyond one skill, agent, or plugin, and before any unconfirmed whole-repo structural pre-pass.
- `evolving-config` output findings now support optional `<category[/subtype]>` tags such as `routing/thin-router` and `context/weak-pointer`.

## [6.2.0] - 2026-06-30

### Added

- Added a new `writing-skills` skill for creating, splitting, slimming, and routing repository skills, references, overlays, and plugin placement.
- Added `skill-principles.md` and `repo-conventions.md` references for skill authoring, invocation decisions, progressive disclosure, pruning, and local build/export rules.
- Added `skill-architecture.md` for `reviewing-instructions` so skill and agent reviews can diagnose invocation fit, thin-router risk, weak pointers, completion criteria, premature completion, and no-op or sprawl failure modes.
- Added focused compile coverage for the new `writing-skills` source skill.

### Changed

- Expanded the `discovery` plugin from 6 to 7 skills and updated public catalogs and counts across AGENTS.md, README, marketplace manifests, and generated target exports.
- `reviewing-instructions` now runs a conditional skill-architecture pass for skill and agent instruction files while keeping the existing score model unchanged.
- `reviewing-instructions` findings can now label subtypes such as `thin-router`, `weak-pointer`, `no-op`, `duplication`, `sediment`, and `sprawl` under the existing rubric dimensions.
- `evolving-config` now audits model-invoked context cost, thin-router components, weak pointers to must-read support files, and plugin grouping that loads unrelated instructions together.
- `evolving-config` now routes score-only instruction or prompt review to `reviewing-instructions` instead of treating it as a generic config audit.

## [6.1.0] - 2026-06-29

### Added

- Minimal comment guidance for programming skills across Python, Go, Rust, TypeScript, C# /.NET, Java/Kotlin, shell, and web.

### Changed

- Test guidance now defaults to no comments unless a comment is needed for unobvious fixtures, timing, concurrency, setup, portability, or regression context.
- Go and C# reference patterns now explicitly keep comments short and move longer rationale to docs, issue links, or design notes.

## [6.0.0] - 2026-06-27

### Added

- New `writing-java-kotlin` skill: idiomatic modern Java and Kotlin JVM development with language-specific references for principles, patterns, testing, linting, and CLI guidance. Covers Gradle/Maven toolchains, JUnit 5/Kotest, Mockito/MockK, ktlint, detekt, Spotless, and google-java-format.
- `smart-lint` JVM module (`lint-java-kotlin.sh`): runs `google-java-format -i` on changed `.java` files, `ktlint --format` and `detekt --input` on changed `.kt`/`.kts` files, and falls back to configured Gradle Spotless/detekt tasks when file-scoped tools are absent.
- `test-runner` JVM support: focused Gradle module test filtering (`./gradlew :module:test --tests <Class>`), Maven Surefire class filtering (`-Dtest=<Class> test`), source-to-test mapping for both build systems, and `TEST_RUNNER_FULL=1` Gradle/Maven project-level runs.
- `session-start` JVM project detection: displays `☕ JVM Gradle project` or `☕ JVM Maven project` in session context for repos with `build.gradle*` or `pom.xml`.
- `skill-enforcer` Java/Kotlin routing: auto-suggests `writing-java-kotlin` on `.java`/`.kt`/`.kts` files, Gradle/Maven commands, JVM framework terms (Spring Boot, Ktor, Micronaut, Quarkus), and tooling terms (ktlint, detekt, JUnit, Kotest).
- Language references for `fixing-code` (new `references/` directory): fast repro commands and key failure patterns for C# /.NET, Go, Java/Kotlin, Python, Rust, and TypeScript. Language routing section added to `fixing-code` SKILL.md.
- Language references for `refactoring-code` (new `references/` directory): scope-mapping tools, safe verification gates, and language-specific caveats (binary API compatibility, serialization key breakage, module path changes) for C# /.NET, Go, Java/Kotlin, Python, Rust, and TypeScript. Language routing section added to `refactoring-code` SKILL.md.
- Rust review reference for `reviewing-code`: unsafe block invariants, lifetime edge cases, async/blocking executor conflicts, Rust-specific security checks, and edition-gated version guidance.
- C# and Rust documentation references for `documenting-code`: XML doc comment patterns for .NET, and Rustdoc conventions including `# Safety`, `# Errors`, `# Panics`, and `# Examples` sections.
- Java/Kotlin references for `reviewing-code` and `improving-tests` expanded to full depth matching Go/Rust/TypeScript: tool-enabled gates, all review dimensions (correctness, security, reliability, performance, tests), version-gated checks, and detailed test patterns with JUnit/Kotest/MockK guidance.
- `using-git-worktrees` setup script: JVM dependency setup (`./gradlew testClasses` or `./mvnw -q -DskipTests compile`) and baseline test run (`./gradlew test` or `./mvnw -q test`) alongside existing Go/Python/Rust/Node.
- macOS toolchain documentation: `brew install --cask temurin@25` (JDK 25 LTS) plus `gradle`, `maven`, `kotlin`, `google-java-format`, `ktlint`, `detekt` for fast focused feedback on this laptop.

### Changed

- `programming` plugin expanded from 7 to 8 skills; description updated to include Java/Kotlin alongside C# /.NET, Go, Python, Rust, TypeScript, shell, and web.
- `engineer` fork target list in AGENTS.md and README extended to include `writing-java-kotlin`.
- Hook behavior documentation in README and `docs/pi-extensions.md` updated to cover JVM lint path, focused test commands, and `TEST_RUNNER_FULL=1` JVM behavior.
- GitHub repository description and topics updated: 28 skills, 3 agents, 10 hooks; topics now include `java`, `kotlin`, `rust`, `typescript`.

### Fixed

- `smart-lint` now correctly detects JVM projects from Gradle/Maven build files or `.java`/`.kt`/`.kts` source files without interfering with TypeScript/JavaScript detection (separate `jvm` vs `javascript` project types).
- `test-runner` correctly maps Gradle Java/Kotlin source edits to the nearest module test task with class-level filtering and falls back to the full module test task when no matching test class is found nearby.

## [5.6.0] - 2026-06-27

### Added

- Added a new `writing-csharp` skill with C# /.NET-specific principles, patterns, testing, linting, and CLI guidance.
- Added C# language references for `reviewing-code` and `improving-tests`, plus focused hook regression coverage for `dotnet format` and `dotnet test`.

### Changed

- Expanded the `programming` plugin and public docs to include C# /.NET as a first-class language workflow.
- Updated Pi extension docs and hook behavior docs to describe focused .NET linting and test-target selection.

### Fixed

- `smart-lint` now recognizes `.cs`, `.csproj`, `.sln`, `.props`, and `.targets` edits and runs focused `dotnet format` commands against the nearest safe target.
- `test-runner` now keeps focused .NET edits in scope, runs `dotnet test` on the nearest obvious test project, else the containing solution, else the nearest project, and supports `TEST_RUNNER_FULL=1` for .NET repos.

## [5.5.0] - 2026-06-27

### Added

- Added a new `writing-rust` skill with Rust-specific principles, patterns, testing, and linting guidance.
- Added Rust hook regression coverage for Cargo manifest edits and generated Rust skill-eval fixtures.

### Changed

- Expanded the `programming` plugin and skill catalogs to include Rust as a first-class language workflow.
- Updated hook docs to describe nearest non-root Makefile precedence and the focused-test fallback order.

### Fixed

- `smart-lint` now runs Rust linting for `Cargo.toml`, `Cargo.lock`, and Rust toolchain edits instead of only `.rs` files.
- `test-runner` now restores project fallback by default, honors nearest non-root Makefile test targets, and runs focused Cargo tests for manifest-only Rust changes.
- Regenerated marketplace manifests and target-specific artifacts to keep distributed outputs aligned with source behavior.

## [5.4.4] - 2026-06-23

### Fixed

- `lint_json` in the smart-lint hook now skips files that have a shebang on line 1, preventing false JSON parse errors on scripts stored with a `.json` extension.

## [5.4.3] - 2026-06-23

### Changed

- Removed the bundled Pi `subagent` extension — cc-thingz now delegates to any compatible external pi-subagents package (`nicobailon/pi-subagents` recommended, install with `pi install npm:pi-subagents`).

### Fixed

- Aligned Pi agent frontmatter with nicobailon/pi-subagents field names: removed `skills: none` (was causing a missing-skill error), `max_turns` (unrecognized field), and `prompt_mode` (already the default).

## [5.4.2] - 2026-06-16

### Added

- Added a Simplicity (over-engineering) review dimension and a Simplify-focus delete-list mode (`delete`/`stdlib`/`native`/`yagni`/`shrink`, net-lines metric) to the `reviewing-code` skill.

## [5.4.1] - 2026-06-04

### Added

- Added turnkey Playwright screenshot helpers for single URLs and URL-template sequences, including JSON manifests with titles, screenshot paths, console errors, network failures, and bad HTTP responses.
- Added regression tests for the Playwright runner and screenshot helpers.

### Fixed

- Hardened the Playwright support runtime so scripts can import Node modules or Playwright explicitly while still receiving injected browser globals.
- Kept runner status logs off stdout for reliable JSON output, preserved caller working directories, and stopped writing execution temp files into the skill directory.
- Improved browser automation guidance for Pi and headless harnesses to prefer screenshot and manifest evidence when no visible browser is exposed.

## [5.4.0] - 2026-06-03

### Changed

- Collapsed the spec-driven workflow from seven public spec skills into one lightweight `spec-flow` skill that plans one slice, executes one task, checkpoints or closes, and repeats.
- Replaced the multi-skill `specctl` helper with a smaller state-only CLI for `.spec/` artifacts, readiness, sessions, checkpoints, validation, dependencies, and completion evidence.
- Updated spec-flow documentation, method guidance, README catalog counts, and generated Claude, Codex, Gemini, and Pi artifacts for the 25-skill catalog.

### Removed

- Removed the separate `spec-init`, `spec-interview`, `spec-plan`, `spec-new`, `spec-status`, `spec-work`, and `spec-done` skills from the installable spec-flow plugin.

### Fixed

- Updated spec-related skill-enforcer routing and tests to match the single `spec-flow` skill while keeping neighboring skills independent.

## [5.3.0] - 2026-06-03

### Changed

- Reworked `documenting-code` around reader-aware documentation updates: human docs, agent-facing docs, code comments, and language-specific documentation guidance now stay grounded in code facts, use smaller doc deltas, and apply tighter Claude tool and workflow limits.
- Reworked `brainstorming-ideas` to prefer interactive question tools over plain-text numbered menus, tightened the grill protocol, reduced the Claude overlay to platform-specific deltas, and added paused/routed output handling.
- Reworked `deploying-infra` into a validate-first deployment workflow with explicit apply confirmation for every environment, validate-only handling for Dockerfiles and GitHub Actions, repo-detected deploy commands, stronger blocked/failure outputs, and more realistic validation checklists.
- Reworked `fixing-code` so the Claude overlay and tool envelope now support read/edit/write/questioning flows, scoped one-defect fixes, blocked/proposed-change handling, and tighter route-away rules for browser-only debugging.
- Reworked `improving-tests` so the Claude overlay can actually apply test changes, emits blocked/proposed-change outputs, follows convention-first language references, and uses leaner Go, Python, TypeScript, and Web test guidance without absolute rules.
- Reworked `researching-web` around a single canonical `Research Result` output contract, task-driven web-tool selection, stronger source-grounding, explicit source-conflict handling, and stale-source-risk reporting.
- Updated README and AGENTS catalog copy to match the 31-skill suite and the revised deployment and research skill scopes.

### Removed

- Removed the low-use `exploring-repos` skill and DeepWiki routing. Public repo architecture questions now fall back to normal web research, docs lookup, GitHub CLI, or local exploration instead of a dedicated skill.

### Fixed

- Fixed the README skill-count badge so it matches the current 31-skill catalog.
- Fixed instruction/tool drift across the updated skills by regenerating all target-specific `dist/` artifacts from `src/`.

## [5.2.0] - 2026-06-03

### Changed

- Reworked `evolving-config` into a review-first AI coding-agent configuration audit workflow: fixes now require an explicit request, `--fix`, or named approval before changing permissions, sandbox policy, hooks, MCP servers, model routing, package installs, private config, or managed settings.
- Added platform-specific guidance for Claude Code, Codex, and Pi configuration surfaces, including settings, context files, skills, agents, hooks, MCP, sandbox and approval policy, packages, extensions, prompts, and generated-export rules.
- Tightened the `evolving-config` rubric around evidence, least privilege, generated-file source of truth, routing precision, context efficiency, and validation readiness.
- Updated the Claude overlay to use local config evidence first, official docs and changelogs second, and broad web research only for gaps or ecosystem comparisons.
- Updated the `discovery` plugin and catalog descriptions to describe research, docs lookup, repo exploration, instruction review, and agent configuration audits.

### Fixed

- Removed Gemini from `evolving-config` best-practice scope; explicit Gemini requests now get local-file review only with the coverage gap stated.
- Removed stale audit/apply mode conflicts so review-only prompts no longer drift into fix prompts.

## [5.1.0] - 2026-06-03

### Changed

- Tightened `refactoring-code` into a focused batch-refactor workflow with
  explicit route-away rules, behavior-preservation gates, mapped-site evidence,
  public API compatibility guidance, and optional GitNexus/codegraph impact
  checks for renames, moves, extracts, and broad restructures.
- Reworked `fixing-code` around a reproducible feedback loop: reproduce first,
  diagnose with evidence, patch the smallest root cause, add regression coverage
  where a real seam exists, and clean up temporary instrumentation before
  reporting success.
- Reworked `improving-tests` around behavior seams, characterization tests,
  TDD slices, coverage-as-signal guidance, flaky/slow/dead-test review checks,
  and optional GitNexus/codegraph evidence for affected flows and high fan-in
  regression surfaces.
- Upgraded `reviewing-code` with quick, standard, deep, team, and external modes;
  a dedicated severity/confidence rubric; explicit score caps; Needs review
  handling for missing context; consolidated subagent/external-review rules; and
  focused GitNexus/codegraph guidance for PR blast radius and missed caller or
  test coverage checks.
- Rebuilt `reviewing-instructions` around a canonical 0-10 band-first scoring
  rubric with hard gates, caps, confidence, calibration anchors, model alias
  resolution, and scoped lint pre-pass support for more stable repeated scores.
- Simplified review language references for Go, Python, TypeScript, and Web so
  they are read-only compatible, tool-aware without being tool-first, and focused
  on concrete defect classes instead of tutorial-style examples.

### Fixed

- `lint-instructions.py` now honors explicit file, directory, and plugin scopes
  instead of reporting unrelated whole-repo findings during targeted instruction
  reviews.
- The instruction-scoring rubric and model references now pass their own format
  lint rules, avoiding self-reported horizontal-rule, italic, and bold-overuse
  findings.
- README and AGENTS skill catalogs now describe the updated review, debugging,
  testing, refactoring, and instruction-scoring workflows.

## [5.0.0] - 2026-06-02

### Changed

- Reorganized the installable plugin catalog from eleven source plugins to
  seven coherent plugins: `browser`, `dev-flow`, `discovery`, `git-flow`,
  `infra-ops`, `programming`, and `spec-flow`.
- Renamed `browser-automation` → `browser`, `dev-tools` → `discovery`, and
  `spec-dev` → `spec-flow`, and consolidated `go-dev`, `py-dev`, `ts-dev`,
  and `web-dev` into `programming`.
- Added declarative plugin dependencies in source manifests:
  `browser` → `programming`, `programming` → `dev-flow`, and
  `spec-flow` → `dev-flow`.
- Merged `reviewing-cc-config` into `evolving-config`, keeping config review
  and config-improvement workflows in one skill with review-only and
  apply-fixes modes.
- Clarified `cc-thingz` as “Coding Companion” in the top-level docs and reduced
  Claude-first framing in the README and AGENTS catalog.
- Kept `revdiff-plan-review` as an optional Pi bridge hook and assigned it to
  `spec-flow` instead of leaving it orphaned.

### Removed

- Removed the empty `test-e2e` plugin.
- Removed thin or redundant skills: `analyzing-usage`, `learning-patterns`,
  and `parsing-documents`.
- Removed dead `skill-enforcer` routes for deleted or phantom skills:
  `learning-patterns`, `reviewing-cc-config`, `using-gemini`, and `coding`.

### Fixed

- Updated README, AGENTS, contributing docs, release-mirror rewrite rules,
  generated manifests, and hook/test fixtures to match the new plugin layout,
  names, counts, and configuration surface.
- Regenerated all marketplace manifests, plugin outputs, and target-specific
  artifacts for the 5.0.0 layout.

## [4.12.0] - 2026-06-02

### Changed

- Renamed the user-facing browser workflow from `testing-e2e` to
  `browser-automation`, broadened it to rendered UI exploration, validation,
  screenshots, recordings, and browser-flow tests, and made `playwright-skill`
  support-only.
- Slimmed `playwright-skill` from a Playwright tutorial into a runtime-only
  helper reference, fixed dev-server detection, and aligned temporary scripts
  and artifacts under `/tmp/playwright-*`.
- Folded `debating-ideas` into `brainstorming-ideas` and retained the
  challenge protocol as a conditional reference.
- Consolidated Context7 command guidance into `looking-up-docs`, keeping docs
  lookup in one user-facing skill with official-source and web fallback
  references.
- Tightened runtime-neutral instruction wording across several support skills
  and generated targets.
- Plugin and marketplace versions bumped to 4.12.0.

### Removed

- Removed standalone `testing-e2e`, `debating-ideas`, and `context7-cli` skill
  entries after their behavior moved into the replacement skills above.

## [4.11.0] - 2026-06-01

### Fixed

- Pi `ask_user_question` now keeps choices visible for long prompts by wrapping
  and capping question text before rendering options.
- The fix covers both single-select selector prompts and multi-select editor
  prompts, with regression tests for each path.

## [4.10.1] - 2026-06-01

### Changed

- Tightened `writing-go` instructions and Go references for leaner scope,
  version-gated APIs, dependency-aware concurrency guidance, and lowercase
  reference filenames.

## [4.10.0] - 2026-06-01

### Changed

- Tightened `committing-code`, `writing-python`, and `writing-typescript`
  instructions for leaner routing, conditional references, less duplicate
  guidance, and stronger project-first language.
- Stopped auto-routing repo-wide code search and architecture-analysis prompts
  from `skill-enforcer`; companion plugins can own those workflows without
  cc-thingz naming or depending on them.
- Trimmed `reviewing-code` and `refactoring-code` to changed-code review and
  behavior-preserving batch refactors, removing repo-wide architecture/search
  guidance.
- Plugin and marketplace versions bumped to 4.10.0.

### Fixed

- `test-runner` hook: disabled broad project fallback by default and removed
  nearest-Makefile target fallback so focused runs avoid unrelated targets.

### Removed

- Removed unused `watch-team` and `ccgram-messaging` skills, including plugin
  wiring, skill-enforcer routing, generated outputs, and skill eval fixtures.
- Removed `searching-code`; repo-wide code search, AST evidence, codegraph, and
  GitNexus workflows are now outside cc-thingz.
- Removed `improving-codebase-architecture`; architecture review/design/planning
  is now outside cc-thingz.

## [4.9.6] - 2026-05-31

### Fixed

- `test-runner` hook: focused pytest no longer false-fails on support files
  such as `conftest.py`, treats pytest exit code 5 as no-tests success, and
  handles `uv` extras/dependency groups before falling back to local pytest.
- `test-runner` hook: hardened non-Python focused tests — nearest non-root
  Makefile targets now win over broad package fallbacks, Vitest/Jest tolerate
  no related tests, JS helpers under test directories route through related-test
  mapping, full mode can run Vitest/Jest/Bats directly, and failing test
  commands report their real exit code.
- `test-runner` hook: package script detection can use `node` or `bun` when
  `python3` is unavailable or unusable.

## [4.9.5] - 2026-05-29

### Removed

- `docs/skill-format.md` — documented a sidecar model (`SKILL.pi.md`,
  `flat/skills-codex/`) that no longer matches the overlay build;
  `CONTRIBUTING.md` is the accurate authoring reference.
- `scripts/build/migrate_skills.py` and `scripts/build/migrate_hooks.py` —
  one-shot helpers for the completed legacy->`src/` migration, not wired into
  the build or CI. Their tests are dropped; `src/hooks` layout tests remain.

## [4.9.4] - 2026-05-29

### Fixed

- `notify` hook: improved back-navigation in Kitty + tmux — recovers tmux
  client metadata so detection works when `TERM_PROGRAM=tmux` masks the
  terminal, and the click-to-navigate command now chains `open` → kitty
  `focus-tab` → tmux `switch-client` → `select-window` → `select-pane`.
- `notify` hook: less noise — skips `idle_prompt` when the tmux pane is
  already focused (permission prompts still always fire), recovers the real
  `TERM_PROGRAM` from the tmux server env so iTerm/WezTerm under tmux activate
  the right app instead of Terminal.app, and drops the last-commit-subject
  substitution that cluttered idle messages.

## [4.9.3] - 2026-05-28

## [4.9.2] - 2026-05-28

### Changed

- Expanded `reviewing-instructions` to review agent-targeted markdown beyond
  `AGENTS.md` and `CLAUDE.md`, including `body.md`, `references/*.md`, linked
  markdown, and custom prompt/context/rules docs.
- Taught the `reviewing-instructions` linter to discover canonical instruction
  entrypoints, linked support markdown, and heuristic agent-facing instruction
  files while skipping ordinary docs and test fixtures.
- Updated README and skill catalog docs to match the broader
  `reviewing-instructions` scope.

## [4.9.1] - 2026-05-20

### Changed

- GitHub release notes now render from the curated `CHANGELOG.md` section for
  the tag, then append the plugin table and install snippet.
- Made code search skills AST-first by folding ast-grep guidance into
  `searching-code` and tightening skill-enforcer routing.

## [4.9.0] - 2026-05-19

### Added

- Added focused hook execution for edited files across lint, format, and tests.
- Added compact linter/test output for AI-agent feedback loops.
- Added project fallback support for package scripts and Makefile targets.

### Changed

- Moved focused tests to agent-stop time and kept post-edit work lint/format-only.
- Updated Python, Go, and JavaScript test commands for faster failure feedback.
- Documented hook controls, fallback order, and exit-code behavior.
- Plugin and marketplace versions bumped to 4.9.0.

## [4.8.3] - 2026-05-18

### Fixed

- Made `smart-lint` compatible with macOS Bash 3.2 so post-edit linting no
  longer false-passes when `mapfile` or associative arrays are unavailable.
- Added regression coverage to keep Bash 4-only constructs out of `smart-lint`.
- Plugin and marketplace versions bumped to 4.8.3.

## [4.8.2] - 2026-05-18

### Changed

- Clarified Python skill guidance for catching multiple exception types: prefer
  parenthesized tuple syntax like `except (KeyError, json.JSONDecodeError) as exc:`
  and avoid Python 3.14-only bare comma syntax.
- Plugin and marketplace versions bumped to 4.8.2.

## [4.8.1] - 2026-05-18

### Changed

- **Plugin renames**: shorter, consistent names across all 9 plugins.
  `dev-workflow` → `dev-flow`, `python-dev` → `py-dev`,
  `typescript-dev` → `ts-dev`, `testing-e2e` → `test-e2e`,
  `spec` → `spec-dev`. The `marketplace_name` override is removed — the
  plugin directory name is now the marketplace display name. cc-forge mirror
  names are unchanged (managed by `MIRROR_NAMES` in `rewrite-mirror.py`).
- Plugin and marketplace versions bumped to 4.8.1.
- README and docs updated to reflect new plugin names.

## [4.8.0] - 2026-05-17

### Changed

- **Agent consolidation (39 → 3)**: collapsed 39 language/domain-specific
  agents into 3 role agents with disjoint enforced capability envelopes —
  `engineer` (Read/Edit/Write/Bash, the sole mutator), `reviewer`
  (Read/Grep/Glob/LS only, provably non-mutating), `advisor` (unchanged;
  ships to Codex, Gemini, and Pi — Claude excluded, it has a built-in
  advisor). Domain procedure and output contracts moved into role-agnostic
  skills; per-language content moved into `references/<lang>.md` inside each
  skill. Routing ambiguity across ~24 indistinct agent keys structurally
  eliminated. See `docs/agent-audit-2026-05-16.md` and the executed plan in
  `docs/plans/completed/`.
- Per-language idioms folded into `writing-<lang>/references/PATTERNS.md`;
  per-language review, test, docs, and architecture content moved into skill
  `references/` directories.
- **Skills consolidation (45 → 43)**: folded `grill-me` into
  `brainstorming-ideas/references/grill-protocol.md` and `spec-core` into
  `spec-status` (orientation + `references/specctl-commands.md`; the bundled
  `specctl.py` relocated and sibling wrappers repointed). Seven heavy skills
  moved ~1,400 inlined lines into conditionally-loaded `references/` files
  (`spec-work`, `spec-plan`, `spec-interview`, `deploying-infra`,
  `using-cloud-cli`, `analyzing-usage`, the four `writing-*`,
  `reviewing-code`, `reviewing-cc-config`). ~6 routing boundaries tightened.
  No capability dropped. See `docs/plans/completed/20260517-skills-audit.md`
  and the executed plan in `docs/plans/`.
- **Gemini CLI agents**: all three role agents now compile to Gemini CLI
  format with a hard `tools:` allowlist in frontmatter; `reviewer` is
  enforced read-only, `advisor` restricted to read + `run_shell_command`.
- **`bun test --isolate`**: each Pi extension test file now runs in a fresh
  module registry, preventing `mock.module` leakage across files on Linux.

### Added

- **`looking-up-docs`** skill: re-split from `context7-cli` as a
  three-tier fallback chain (ctx7 → Perplexity → platform web tools)
  with its own tool permissions.
- **`parsing-documents`** skill: replaces the deleted `pdf-parser` agent with
  vendor-neutral document extraction.

## [4.7.0] - 2026-05-16

### Changed

- **`using-git-worktrees`**: worktrees now live under a single per-project
  root `<project>.worktrees/<branch-slug>` (sibling of the main repo)
  instead of flat `../<project>-<slug>` siblings. The root is derived from
  the main worktree, so create and cleanup work correctly even when
  invoked from inside another worktree, and the root is removed once its
  last worktree is cleaned up.

### Added

- **`using-git-worktrees` PR-merge cleanup**: `scripts/cleanup-worktree.sh`
  removes a worktree and deletes its branch, strict by default — refuses
  unless `gh` confirms the PR is MERGED (`--force` to override). Handles
  the squash/rebase `git branch -d` "not fully merged" trap, `cd`s out of
  the worktree before removing it, runs `git fetch --prune`, and prunes
  the now-empty root.

## [4.6.0] - 2026-05-15

### Added

- **Pi hook-bridge**: synthetic `cc-hooks:invoke` tool exposes CC-style hook
  events to Pi (`Setup`, `PermissionRequest`/`Denied`, `TaskCreated`/`Completed`,
  `TeammateIdle`, `ConfigChange`, `FileChanged`, `WorktreeCreate`/`Remove`,
  `Elicitation`/`Result`). Existing CC hooks run unmodified.
- **`ExitPlanMode` plan-review gate**: routes plan submissions through the
  `revdiff-plan-review` hook (29 min timeout inside a 30 min outer wait), fails
  open when the plugin is absent or upstream raises.
- **Plugin-contributed hooks**: Pi packages can register hooks via the
  `cc-thingz.hooks` field in their `package.json`. Commands are validated:
  must be absolute paths inside the package dir or use `${PKG_DIR}`, and
  shell metacharacters (including `\n`, `\r` to block multi-line smuggling)
  are rejected.
- **Hook progress protocol**: hooks may emit `^^PROGRESS N msg` lines on
  stderr; markers are stripped before stderr reaches the LLM feedback loop.
- **JSONL telemetry**: each hook run appends one line to
  `~/.pi/agent/logs/hooks.log` with event, source, exit code, duration,
  timeout flag, and a 500-byte stderr head. Auto-rotates at 10 MB.
- **`/hooks` UX**: source labels (`bundled` / `global` / `project` / `package`),
  per-hook toggle, and global-scope disable list.
- **`PI_HOOK_TIMEOUT_SEC`**: hooks read the parent's effective timeout and
  self-bound below it so they can exit with a blocking message before SIGKILL.
- **Two-tier timeouts**: synthetic hook callers opt into a non-interactive
  floor so interactive flows keep their longer ceiling.

### Changed

- **Hook-runner modularization**: `hook-runner.ts` split into focused
  sub-modules with a CC anti-corruption layer; `config.ts` further split into
  `config-paths` / `config-parse` / `config-package` / `config-persist` /
  `config-summary` (514 → 175-line facade).
- **`classifyExecResult` extracted** from `runHook` so timeout / overflow /
  numeric-exit branches are unit-testable; `RunHookOptions.onProgress`
  removed (no Pi consumer subscribed).
- **`hooks.json` generated from `meta.yaml`** at build time instead of being
  hand-maintained; build fails loud when a Pi-mapped event is missing from
  `PI_EVENT_ORDER`.
- **`NON_BLOCKING_HOOK_EVENTS` broadened** to cover all post-fact event types
  so a misbehaving hook can't surface stale "denied" results.
- **`HooksConfig.SubagentStop` marked `@deprecated`**: Pi has no native
  subagent-stop runtime event; hooks registered under this key never fire.

### Fixed

- Hook telemetry now records `entry.eventName` (e.g. `PreToolUse`) instead of
  the command path.
- `invokeSyntheticHook` guarded against event-bus teardown after session end.
- Maxbuffer overflow surfaces an explicit cap notice prepended to stderr.
- Hook-bridge: leak in event-handler registration, timeout off-by-one, empty
  `PATH` fallback, and config-change reload debounce.
- `make build` skips `__pycache__` when copying hook support files.

## [4.5.3] - 2026-05-13

### Added

- **`test-runner.sh` multi-ecosystem support**: auto-detects 12 languages (Python,
  JS/TS, Go, Rust, Ruby, Java/Maven, Gradle, .NET, Elixir, PHP, Swift, shell/bats).
  Python uses `uv run pytest` → `.venv/bin/pytest` → `python3 -m pytest` — bare
  `pytest` eliminated to avoid stale shebang wrapper failures.
- **JS framework inference**: detects lockfile-based package manager (bun/pnpm/yarn/npm)
  and infers test framework from config files (`vitest.config.*`, `jest.config.*`,
  `.mocharc.*`) when no `"test"` script exists in `package.json`.
- **Makefile escape hatch in `test-runner.sh`**: checks for `test`, `tests`, `check`,
  or `verify` targets before any language detection — lets projects wire any tool
  without touching the hook. Opt out with `.nomake` file or `SKIP_MAKE=1` env var.
- **`notify.sh` multi-agent support**: agent name detected from JSON payload title,
  `$CLAUDE_CODE_VERSION` env, or "Agent" fallback. Notification group is now
  `${agent_slug}-${session_id}` for proper per-agent separation. Git branch and last
  commit message appended to idle notifications.

### Changed

- README: "Hook Prerequisites" section added with 12-language detection matrix,
  test runner fallback order, linter/formatter, and recommended installs per ecosystem.
- README: Codex and Gemini hook configuration documentation updated.

## [4.5.2] - 2026-05-13

### Fixed

- **Codex hook manifest filename**: renamed `codex.hooks.json` → `hooks.json`;
  Codex discovers plugin hooks via `hooks/hooks.json` by default and ignores
  the `hooks` field in `plugin.json`, so hooks were silently not installed.
  Added `codex_hooks = true` feature flag to `~/.codex/config.toml` (required
  for hooks to fire at runtime).
- **Gemini hook event mappings**: `userpromptsubmit` was mapped to the
  non-existent `UserPromptSubmit` Gemini event; corrected to `BeforeAgent`
  (fires after prompt submission, before planning). `notification` was mapped
  to `None` for Gemini despite Gemini supporting the `Notification` event;
  the `notify` hook is now wired in.

## [4.5.1] - 2026-05-13

### Fixed

- **Hook script casing**: `HOOK.*` → `hook.*` rename now committed to git index;
  macOS case-insensitive filesystem hid the mismatch from CI (Linux is case-sensitive).
- **`rewrite-mirror` workflow**: install `pyyaml` and `uv` before running the script,
  fixing CI failures on cc-forge mirror on every push.

## [4.5.0] - 2026-05-13

### Changed

- **Pi Notification hook consolidated**: `notify.ts` Pi extension removed; `notify.sh`
  is now wired directly in `hook-runner` as a `Notification` event dispatched from
  `agent_end`. All Pi hooks now flow through the shared hook scripts.

## [4.4.0] - 2026-05-13

### Added

- **`file-protector` Codex support**: hook now handles `apply_patch` multi-file
  patches, blocking any patch that touches a protected path and warning on lock files.
  Wired into Codex `PreToolUse` with `^apply_patch$` matcher in
  `codex.hooks.json`.

### Changed

- **`file-protector` rewritten in Python**: replaces the shell script with a
  config-driven Python hook supporting both `file_path` (Claude Code / Gemini) and
  `patch` (Codex) input formats. Config overrides via
  `~/.claude/hook-config.json` — set `protectedPatterns: []` or
  `lockFilePatterns: []` to clear defaults.
- **Hook entry-point naming**: convention changed from `HOOK.*` to `hook.*`;
  build pipeline glob updated accordingly.

### Fixed

- **`_load_patterns` empty-list override**: `protectedPatterns: []` or
  `lockFilePatterns: []` in config now correctly clears the default pattern
  list instead of silently restoring it (was using truthiness instead of
  `is not None`).

### Tests

- Replaced `test_file_protector.bats` with a pytest suite covering single-file,
  `apply_patch` multi-file, malformed input, and config-override cases including
  explicit empty-list clearing.

## [4.3.0] - 2026-05-12

### Fixed

- **Claude Code plugin hooks**: generated per-plugin `hooks/hooks.json` manifests
  for `dev-workflow` and `dev-tools`, so Claude Code installs their hook scripts
  without manual `settings.json` wiring.
- **Release version bumping**: release script now updates project metadata
  (`pyproject.toml`, `package.json`) and Playwright helper package snapshots in
  addition to plugin manifests.

## [4.2.0] - 2026-05-12

### Added

- **`notify.ts` Pi extension**: fires `terminal-notifier` on `agent_end` — mirrors
  `notify.sh` behavior for Claude Code. Displays `[project] Pi` title, activates the
  Kitty terminal tab via `kitten @ focus-tab`, and focuses the tmux pane. Falls back
  silently if `terminal-notifier` is not installed (`brew install terminal-notifier`).
- **`analyzing-usage` expanded to Pi and Codex**: adds `pi/body.md` (ccusage-pi queries
  with `sessionId`/`projectPath` fields) and `codex/body.md` (ccusage-codex queries with
  `costUSD` fields), plus matching reference sheets. Claude-specific content moved to
  `claude/body.md` overlay.
- **`releasing` project skill** (`docs(releasing)`): critical warning against
  `gh release create` with recovery steps; CI creates the release from the pushed tag.

### Fixed

- **Codex marketplace authentication**: `ON_FIRST_USE` → `ON_USE` in
  `.agents/plugins/marketplace.json` — `ON_FIRST_USE` is not a valid Codex value.

### Improved

- **Pi install documentation**: `pi install git:github.com/alexei-led/cc-thingz` is now
  the primary install path for extensions and skills; agents still require a symlink.
  README and CONTRIBUTING updated for all four platforms (Claude Code, Codex, Gemini, Pi).

## [4.1.0] - 2026-05-12

### Added

- **Pi frontmatter overlays for all 38 agents**: each agent now has a `pi/frontmatter.yaml`
  tuning model, thinking level, tool restrictions, and turn limits for the Pi coding agent.
  Model tiers: `openai-codex/gpt-5.5` (engineer/heavy agents), `openai-codex/gpt-5.4`
  (review/docs/planning agents), `openai-codex/gpt-5.4-mini` (scout, pdf-parser).
  Uses provider-qualified model IDs (`openai-codex/` prefix) to avoid fuzzy-match ambiguity
  across azure-openai-responses, github-copilot, minimax-cn, and openai-codex providers.
- **Pi pipeline agents enhanced**: `scout`, `planner`, `reviewer`, `worker` now carry
  explicit `model`, `max_turns`, `thinking`, and (for `worker`) `prompt_mode: append`
  so the agent inherits the parent CLAUDE.md context. Turn budgets: scout 15, planner 20,
  reviewer 30, worker 50.
- **Pi allowlist extended** (`scripts/build/overlay.py`): `max_turns`, `prompt_mode`,
  `memory`, `isolation`, `disallowed_tools` added to the Pi key allowlist so these fields
  are no longer silently dropped when compiling Pi agent output.
- **10 agents made all-platform**: `go-engineer`, `go-simplify`, `infra-engineer`,
  `perplexity-researcher`, `py-simplify`, `python-engineer`, `ts-simplify`,
  `typescript-engineer`, `web-engineer`, `web-simplify` previously had `targets: [claude]`
  or `targets: [claude, pi]`. Targets restriction removed — they now compile for Claude,
  Codex, Gemini, and Pi.
- **`analyzing-usage` skill expanded to Codex and Pi**: targets extended from `[claude]`
  to `[claude, codex, pi]`. Adds `pi/body.md` (ccusage-pi queries, `sessionId` / `projectPath`
  fields), `codex/body.md` (ccusage-codex queries, `costUSD` fields), and matching
  `references/ccusage-pi.md` and `references/ccusage-codex.md` reference sheets.
  Claude-specific content (session profiles, 11 termgraph views) moved to `claude/body.md`
  overlay to prevent leakage into other platforms.

### Improved

- **Agent instruction quality**: 34+ `AGENT.md` files updated — tables converted to bullet
  lists, NOT-guard scope boundaries added, failure-handling sections added, bold pseudo-headers
  converted to real `###` headers.
- **Skill instruction quality**: 9 skill files updated with failure-handling sections, NOT
  guards, and structural fixes.

## [4.0.5] - 2026-05-12

### Added

- **`reviewing-instructions` skill** (replaces `linting-instructions`): model-agnostic instruction
  quality review with 8-dimension scoring (Signal Density, Scope Specificity, Output Structure,
  Format Efficiency, Failure Handling, Grounding Discipline, Routing Precision, Progressive
  Disclosure). Supports `--model` override; looks up model-specific guides from bundled
  `references/models/` (claude, gemini, openai, generic). Bundled linter script
  (`scripts/lint-instructions.py`) moved into the skill; scoring rubric and model-specific
  lint rules (O-prefix, S-prefix) consolidated into `references/` sibling files.
  Multi-target: compiles to all four platforms (claude, codex, gemini, pi).
- **`releasing` project skill** (`.claude/skills/releasing.md`): guided release workflow —
  preflight checks, CHANGELOG update, `scripts/release/release-tag`, and push instructions.

### Removed

- **`linting-instructions` skill** — replaced by `reviewing-instructions`.
  `scripts/validate/lint-instructions.py` moved into the skill bundle.
  `docs/instruction-lint-rules.md` merged into `references/scoring-rubric.md` and
  `references/models/claude.md`.

## [4.0.4] - 2026-05-12

### Fixed

- **Pre-push hook**: auto-commits stale `dist/` artifacts instead of failing hard —
  prevents push blocking when `make build` output wasn't staged before push.
- **CONTRIBUTING.md**: corrected inaccuracies introduced by recent refactors (build paths,
  hook names, script locations).

### Changed

- **Tests**: unified design, eliminated duplication, added coverage configuration across
  all test modules.

## [4.0.3] - 2026-05-12

### Changed

- **`spec` skill** split from monolithic design into 8 hierarchical sub-skills
  (`spec-core`, `spec-init`, `spec-interview`, `spec-plan`, `spec-work`, `spec-status`,
  `spec-done`, `spec-help`) using hyphen-based naming. Trigger patterns and
  skill-enforcer updated accordingly.

### Fixed

- Specctl test path updated after `spec` → `spec-core` rename.
- Golden test fixtures regenerated for playwright-skill and preamble changes.

## [4.0.2] - 2026-05-12

### Changed

- **README and CONTRIBUTING** updated to match current project structure:
  removed references to deleted `docs/skill-compiler-design.md`, removed stale
  root-level `skills`/`hooks` symlinks and `GEMINI.md` from layout docs,
  corrected `dist/pi/` path to include `extensions/`, fixed Gemini hooks path,
  dropped non-existent `using-gemini` skill and `performance-monitor` hook from
  reference tables, removed phantom "9 commands" count from totals.
- **LLM-optimized formatting** applied across all 182 agent and skill instruction
  files: removed horizontal rule separators, converted standalone bold pseudo-headers
  to real `###` headers, stripped low-signal italic markup. Reduces token waste
  without changing instruction semantics.
- **Format lint rules** added (`docs/instruction-lint-rules.md`) and enforced via
  `scripts/validate/lint-instructions.py` (rules: F-NO-TABLE, F-NO-DIAGRAM,
  F-NO-HR, F-NO-ITALIC, F-BOLD-SPARSE).
- **AGENTS.md** consolidated into single project instruction file; `CLAUDE.md`
  now imports it via `@AGENTS.md` to eliminate duplication.

### Removed

- `docs/skill-compiler-design.md` — design is encoded in the compiler source
  and the `CONTRIBUTING.md` layout; the separate design doc was stale.
- Legacy top-level `hooks/`, `agents/`, and `skills/` symlinks removed.

## [4.0.1] - 2026-05-11

### Fixed

- **Marketplace identifier** renamed from `cc-thingz` to `alexei-led-cc-thingz` to match
  the key registered in `settings.json`. Eliminates `/doctor` errors reporting
  "plugin not found in marketplace alexei-led-cc-thingz".
- **Plugin metadata URLs** corrected in all nine plugin manifests — `homepage` and
  `repository` fields now reference the `cc-thingz` repository instead of the old
  `cc-forge` URL.

## [4.0.0] - 2026-05-11

### Added

- **Multi-target skill compiler** (`scripts/build/compile_skills.py`). Single source
  of truth under `src/plugins/*/` compiles to three independent target trees:
  `dist/claude/`, `dist/codex/`, `dist/pi/`. Per-target overlays (e.g.
  `src/plugins/foo/skills/bar/claude/SKILL.md`) merge cleanly over the base without
  polluting other targets.
- **Per-plugin Claude manifests** (`.claude-plugin/plugin.json` in each
  `dist/claude/plugins/<name>/`). Each plugin now ships its own manifest with
  name, version, description, and homepage — enabling per-plugin installs and
  future independent versioning.
- **Codex agent support** — 13 role agents (go-_, py-_, ts-\* impl/docs/tests/idioms/
  simplify/qa + docs-keeper) compiled to `dist/codex/` with Codex-compatible frontmatter
  (drops `model`, renames `effort` → `reasoning_effort`).
- **Pi extension support** — Pi-specific skills and agents compiled to `dist/pi/`
  with smart-home and raspi-cam tooling preserved separately from Claude/Codex targets.
- **Gemini extension improvements** — `gemini-extension.json` regenerated from
  `src/` with consistent structure; `scripts/build/generate_gemini.py` replaces
  the old ad-hoc script.
- **New skills**: `context7-cli` (library docs lookup), `learning-patterns`
  (code pattern extraction), `looking-up-docs` (multi-source doc research).

### Removed

- **Old source paths and scattered generators retired.** The skill compiler
  migration (`docs/plans/completed/20260511-skill-compiler-migration.md`)
  is finished: `plugins/*/skills/`, `plugins/*/agents/`, `plugins/*/commands/`,
  `plugins/*/skills-codex/`, `plugins/*/skills-pi/`, `plugins/*/agents-pi/`,
  `plugins/*/hooks/`, `platforms/pi/`, and `flat/` are gone. The single
  source of truth is now `src/`, and all generated artifacts live under
  `dist/<target>/` plus the three root manifests (`.claude-plugin/marketplace.json`,
  `.agents/plugins/marketplace.json`, `gemini-extension.json`).
- **Deleted generators**: `scripts/build/generate-skills.py`,
  `generate-subagents.py`, `generate-hooks.py`, `generate-agents-md.py`,
  `generate-flat.sh`, `scripts/release/install-pi-exports.sh`, and
  `scripts/_common.py`. `make flat`, `make sync-hooks`, `make generate-hooks`,
  `make overlays`, `make pi-overlays`, `make pi-agents`, `make agents-md`,
  and `make validate-no-plugin-evals` were removed from the Makefile.
- **Obsolete docs**: `docs/pi-skill-export.md` (replaced by README + the
  new design doc `docs/skill-compiler-design.md`).
- **`<!-- CC-ONLY: ... -->` markers** stripped from `src/` content;
  Claude-only artifacts now express intent via base `targets: [claude]` or
  a `claude/` overlay instead of inline markers.
- **`validate-config.py` slimmed down** to validate only the three root
  manifests + `AGENTS.md`; per-source vendor-neutrality is enforced by
  `validate_genericity.py` and golden-file tests in `tests/test_compile_*.py`.

### Changed

- **`scripts/` reorganized** into thematic subdirectories so the three
  audiences are no longer mixed:
  `scripts/build/` (codegen + `_common.py` + `preambles/`),
  `scripts/validate/` (config & instruction linters),
  `scripts/evals/` (paid OpenAI skill-eval workflow),
  `scripts/release/` (`install-pi-exports.sh`, `rewrite-mirror.py`,
  `release-tag`), `scripts/git-hooks/` (versioned commit/push hooks).
  All Makefile targets, CI workflows, docs, tests, and watermarks updated.
  Generated overlays got a one-time watermark refresh.
- **`scripts/build/_common.py`** — extracted shared helpers (`ROOT`,
  `iter_plugin_dirs`, `strip_cc_body`, `remove_empty_dirs`, `sync_files`,
  `DesiredFile`, frontmatter import guard) used by `generate-skills.py`,
  `generate-subagents.py`, `generate-hooks.py`, `generate-agents-md.py`,
  `validate-config.py`. ~180 LOC of duplication removed.
- **`tests/conftest.py`** — adds a `load_script(name)` fixture for new
  tests; replaces ad-hoc `importlib` boilerplate going forward.
- **Shell hygiene** — standardized all shell scripts on
  `#!/usr/bin/env bash`; added `set -uo pipefail` to `notify.sh`
  (previously had no error guard).
- **`session-start` hook** — ported from bash to Python (`session-start.py`).
  Added a proper pytest suite with broader coverage than the prior bats
  smoke test (git context, `.spec/`, `feature_list.json`, project hints,
  malformed stdin).
- **`bq-cost-check`** — ported from bash to Python
  (`bq-cost-check.py`). Replaces brittle `grep -oP` of `bq` text output
  with `bq --format=json` + `json.loads`, and drops the `bc` dependency.
- **Git hooks** — split into `scripts/git-hooks/pre-commit` (fast: lint +
  validate-config + gitleaks staged, ~3 s) and `scripts/git-hooks/pre-push`
  (heavy: drift detection + full test suite). `make setup` now sets
  `core.hooksPath = scripts/git-hooks` so hooks are version-tracked
  instead of copied to `.git/hooks/`.

### Removed

- **`performance-monitor.sh`** — never wired into `hooks.source.yaml` and
  the README's "PostCompact" claim did not match any registered event.

## [2.2.0] - 2026-05-09

### Added

- **`sequential-thinking` skill** (`plugins/dev-tools/skills/sequential-thinking/`).
  Replaces the `sequential-thinking` MCP server with a pure-prompting skill
  that produces numbered Thought blocks with explicit `(revises N)` and
  `Branch X from N` markers, terminating in a `### Final` block. Portable
  across Claude Code, Codex, Gemini, and Pi. Eval at
  `tests/skill-evals/dev-tools/sequential-thinking/` (3 cases including a
  trivial-lookup boundary that confirms the skill correctly does NOT activate).
- **Regression test** `tests/test_no_mcp_sequential_thinking_in_plugins.py`
  blocks `mcp__sequential-thinking__` from re-appearing in source plugins.
- **Skill-enforcer trigger** for the new `sequential-thinking` skill (matches
  "step by step", "sequential thinking", "reason through this", "plan this out",
  "branch this approach", revise-and-branch language).

### Changed

- **Skill-enforcer regex bugfix**: replaced `[\s-]` (literal `\`/`s`/`-` in BSD
  grep) with `[[:space:]-]` so optional whitespace-or-hyphen separators in
  patterns like `up-to-date`, `end-to-end`, `step-by-step`, and `stress-test`
  actually match space variants when `/usr/bin/grep` is used. Affected
  previously-broken triggers: `researching-web`, `testing-e2e`, `grill-me`,
  `debating-ideas`, `improve-codebase-architecture`, `improving-tests`,
  `searching-code`, `refactoring-code`, `learning-patterns`, `evolving-config`,
  `ccgram-messaging`, `spec:work`, `spec:help`, `spec:interview`.
- **Agent skills lists** for `python-engineer`, `go-engineer`,
  `typescript-engineer`, `infra-engineer`, `spec-planner`: dropped
  `mcp__sequential-thinking__sequentialthinking` from `tools`/`allowed-tools`,
  added `sequential-thinking` to `skills`, rewrote body refs to invoke the
  skill instead of the MCP tool.
- **`/spec:work` command**: dropped `mcp__sequential-thinking__sequentialthinking`
  from `allowed-tools`.

### Removed

- **`MCP_Sequential.md`** (orphaned root doc that described the now-replaced
  MCP). README integrations table updated to point at the skill.

## [2.1.0] - 2026-05-09

### Added

- **Pi TypeScript extensions** (`platforms/pi/extensions/`). 8 extensions that
  mirror Claude-Code-native features in Pi: `smart-lint.ts` (post-edit lint),
  `ask-user-question.ts` (structured ask), `permission-gate.ts` (dangerous bash
  guard), `protected-paths.ts` (blocks writes to `.env`, `.git/`,
  `node_modules/`), `plan-mode/` (`/plan` toggle with step tracking), `todo.ts`
  (`todo` tool + `/todos`, branch-aware state), `subagent/` (single, parallel,
  and chain subprocess spawning), and `structured-output.ts` (terminates the
  agent loop with structured JSON). Deploy via `scripts/install-pi-exports.sh`,
  which now also symlinks `~/.pi/agent/extensions → flat/extensions-pi/`.
- **Gemini CLI hooks** (`hooks/hooks.json`). `BeforeTool` on `write_file|replace`
  → `file-protector.sh`; `BeforeTool` on `run_shell_command` → `git-guardrails.sh`;
  `SessionStart` → `session-start.sh`. All commands resolve via `${extensionPath}`.
- **Codex CLI hooks** (`plugins/dev-workflow/hooks/codex.hooks.json`).
  `PreToolUse` on `Bash` → `git-guardrails.sh`; `SessionStart` → `session-start.sh`.

### Changed

- **Codex hook command paths** switched from `$CLAUDE_PLUGIN_ROOT` to `$PLUGIN_ROOT`.
  `$PLUGIN_ROOT` is the variable Codex injects for plugin-sourced hooks; the old
  `$CLAUDE_PLUGIN_ROOT` alias still works as a compatibility alias but `$PLUGIN_ROOT`
  is now canonical.

## [2.0.0] - 2026-05-09

First-class Pi support, ctx7 CLI replacing context7 MCP, Bun runner coverage,
and an overhauled skill-enforcer hook.

### Added

- **Pi agent exports**. `make pi-overlays` + `make pi-agents` produce
  `flat/skills-pi/` (40 skills: 36 mirrored + 4 Pi-only planning skills) and
  `flat/agents-pi/` (5 subagents: `scout`, `planner`, `reviewer`, `worker`,
  `playwright-tester`). Deploy with `scripts/install-pi-exports.sh --apply`
  (no chezmoi needed) or via the chezmoi recipe in `docs/pi-skill-export.md`.
  Pi requires [`@tintinweb/pi-subagents`](https://github.com/tintinweb/pi-subagents)
  for `Agent` / `get_subagent_result` / `steer_subagent`.
- **Install-script integration tests** (`tests/test_install_pi_exports.py`)
  cover dry-run, apply, idempotency, backup-on-existing, and nested-target
  creation for `scripts/install-pi-exports.sh`.
- **Bun/bunx runner coverage** across all ctx7 and Playwright skills/agents.
  Allowlists now include `Bash(bunx ctx7@latest *)` and `Bash(bunx playwright *)`
  alongside the npx variants. Body examples show both runners; pick by
  lockfile (`bun.lock`/`bun.lockb` → `bunx`, otherwise `npx`).
- **Tool-first / grounding sections** added to web review agents
  (`web-impl`, `web-qa`, `web-tests`, `web-idioms`, `web-simplify`,
  `web-engineer`). Each requires running `html-validate` / `stylelint` /
  `playwright` first and grounding findings in tool output.
- **Skill-enforcer triggers** for `context7-cli`, `grill-me`, and
  `improve-codebase-architecture`; tightened `reviewing-code` and
  `brainstorming-ideas` to exclude overlapping triggers.
- **MCP migration backlog** (`docs/mcp-migration-backlog.md`) tracks remaining
  MCP→CLI work: perplexity-ask, morphllm, deepwiki, sequential-thinking.
- **Pi schedules placeholder** (`.pi/subagent-schedules/README.md`) reserved
  for future cron-style schedules; not deployed by `install-pi-exports.sh`.

### Changed

- **context7 MCP removed from source agents and skills**. 11 Claude Code
  agents (`go-engineer`, `python-engineer`, `typescript-engineer`,
  `infra-engineer`, `web-engineer`, `playwright-tester`, `docs-keeper`, and
  the four `*-simplify` review agents) plus 2 skills (`exploring-repos`,
  `documenting-code`) now invoke `ctx7` via `Bash(ctx7 *)` /
  `Bash(npx ctx7@latest *)` / `Bash(bunx ctx7@latest *)`. Body references
  rewritten to use `ctx7 library` / `ctx7 docs`. Locked by
  `tests/test_no_mcp_context7_in_plugins.py`.
- **Skill instructions strengthened for ctx7 emission**. `context7-cli` and
  `looking-up-docs` now require the response to SHOW the actual `ctx7`
  commands invoked — claiming "I used Context7" without an emitted command
  no longer satisfies the workflow.

### Docs

- **README install rewrite** assumes no chezmoi by default. Each section
  states its CLI prerequisite, links upstream installers, and shows the
  exact symlink targets / settings.json snippets for Codex, Gemini, and Pi.
- **`docs/pi-skill-export.md`** cross-links to `.pi/subagent-schedules/README.md`
  and `docs/mcp-migration-backlog.md`; smoke-check list updated for the new
  `playwright-tester` Pi agent.

### Migration notes

- **Claude Code users**: no action needed. Agents that previously used
  `mcp__context7__*` now use the `ctx7` CLI directly. If `ctx7` is not
  installed, agents fall back to `npx ctx7@latest` / `bunx ctx7@latest`.
- **Codex / Gemini users**: the overlay pipeline already stripped MCP
  references, so behavior is unchanged. Newly added `Bash(bunx …)`
  allowlist entries are pure additions.
- **Pi users (new)**: install `@tintinweb/pi-subagents` then run
  `scripts/install-pi-exports.sh --apply`. See README "Pi" section.

## [1.10.1] - 2026-05-08

### Fixed

- **CI workflow startup**: moved skill-eval workspace configuration out of the invalid `runner.temp` job-level context so GitHub Actions can start CI jobs.

## [1.10.0] - 2026-05-08

### Added

- **Skill eval automation**: added deterministic unit coverage for skill-eval preparation, summaries, Gemini context generation, and export validation.
- **Gemini context generation**: new `scripts/generate-gemini-md.py` plus `make gemini-md` / `validate-gemini-md` keep `GEMINI.md` generated from `flat/skills-codex/`.
- **Fast skill eval workflows**: `SKILL_EVAL_BASELINE`, `SKILL_EVAL_HTML_REPORT`, `skill-evals-fast`, and `skill-evals-both` speed up local iteration and source-vs-overlay checks.

### Changed

- **Skill quality pass**: tightened eval-driven instructions across development workflow, dev-tools, infra, Python, web, and E2E skills; regenerated Codex/Gemini overlays.
- **Skill export hygiene**: validation now catches stale/missing Gemini skill links, stale Gemini skill counts, and Claude-only tool leaks in Codex/Gemini overlays.
- **Docs**: refreshed README, CONTRIBUTING, skill eval docs, `AGENTS.md`, and `GEMINI.md` for 35 exported skills and the new eval workflows.

### Fixed

- **Gemini drift**: `GEMINI.md` now includes all 35 flat Codex/Gemini skills and the root Gemini extension version/count is current.
- **Overlay portability**: stripped Claude-specific MCP/tool names from generated Codex/Gemini skill overlays.

## [1.9.1] - 2026-05-03

### Added

- **Architecture-tier linting** in `smart-lint.sh` (`dev-workflow`): wires `knip` (unused exports / files / deps) and `dependency-cruiser` (boundary rules and import cycles) for TypeScript / JavaScript projects. Both opt-in by their own config-file presence (`knip.json`, `.dependency-cruiser.cjs`, etc.) — no env var to enable. Falls back through `bunx` and `npx` when the binary isn't on `PATH`; emits a stdout install hint (does not block) when no runner is available.
- **Layered hook config** in `smart-lint.sh`: sources `~/.claude/.claude-hooks-config.sh` (global defaults) then `./.claude-hooks-config.sh` (project overrides) so per-project settings override per-user defaults. Per-tool linters keep reading their own project configs (`.golangci.yml`, `pyproject.toml`, `.prettierrc`, `knip.json`, `.dependency-cruiser.cjs`).
- **`SKIP_ARCH=1` env var and `.nolint-arch` marker file** to skip just the architecture tier without disabling fast-tier linters. Existing `SKIP_LINT=1` and `.nolint` continue to skip everything.
- **`plugins/dev-workflow/docs/lint-tools.md`**: new reference doc with install commands (brew / uv / bun) for every tool the hook touches, architecture-tier opt-in instructions, skip recipes, and a pointer to `.golangci.yml` for Go architecture enforcement (`depguard`, `gomodguard`, `cyclop`, `revive`).

### Fixed

- `lint_shell()` now skips `.claude-hooks-config.sh` files. They are sourced (not executed) and routinely written without shebangs, so shellcheck's `SC2148` was incorrectly blocking edits when a project added per-project hook config.

## [1.9.0] - 2026-05-03

### Added

- **`grill-me`** skill (`dev-tools`): focused decision-tree interview on a single existing plan — one question at a time, recommended answer per question, codebase exploration over questions when answerable.
- **`improve-codebase-architecture`** skill (`dev-workflow`): surface architectural friction and propose deepening opportunities (shallow → deep modules) using a strict module/interface/seam/adapter/leverage/locality vocabulary. Includes `LANGUAGE.md` glossary, `DEEPENING.md` (4 dependency categories: in-process, local-substitutable, remote-owned, true-external), and `INTERFACE-DESIGN.md` ("Design It Twice" parallel sub-agent pattern).

### Changed

- **`brainstorming-ideas`** description: routes pure "grill me" requests on a single plan to the new `grill-me` skill; brainstorming-ideas remains the broader brainstorm/design/grill flow.

## [1.8.0] - 2026-04-30

### Added

- **Git guardrails**: new `git-guardrails.sh` hook blocks destructive git commands such as hard resets, force pushes, branch deletion, destructive checkout/restore, and forced cleans while allowing normal push workflows.

### Changed

- **Workflow skills**: enriched existing skills with diagnosis, TDD, test quality, architecture review, domain vocabulary, and zoom-out guidance instead of adding overlapping new skills.
- **`brainstorming-ideas`**: clarified that it brainstorms ideas and stress-tests draft plans before coding; implementation task breakdown remains `/spec:plan`.
- **Spec commands**: simplified planning around vertical slices, blockers/open questions, out-of-scope checks, and durable completion evidence; removed noisy task taxonomy and stale evidence flags.
- **Skill routing**: updated `skill-enforcer.sh` triggers for debugging, TDD, plan grilling, domain terms, zoom-out search, and architecture review without duplicating intent across skills.
- **Instruction quality checks**: expanded the advisory linter with rules for clear names, trigger-rich descriptions, progressive disclosure, and sequential user questions.
- **Docs and exports**: refreshed README/plugin counts, AGENTS.md, flat symlinks, and Codex/Gemini skill overlays for 33 skills, 34 agents, 10 hooks, and 9 commands.

### Fixed

- **Spec completion docs**: removed references to unsupported `specctl done --evidence` usage and aligned examples with the actual CLI flags.

## [1.9.1] - 2026-05-03

## [1.7.1] - 2026-04-19

### Changed

- **`reviewing-code` skill**: replaced unscoped `Bash` with scoped permissions (`Bash(git *)`, `Bash(gh pr *)`, `Bash(gh api *)`, `Bash(rg *)`, `Bash(wc *)`); added `Read`/`Grep`/`Glob`/`LS`/`LSP` for fallback inspection of user-provided file paths
- **24 review sub-agents** (`go-*`, `py-*`, `ts-*`, `web-*` × `qa/impl/tests/idioms/docs/simplify`): scoped unscoped `Bash` to per-language read-only tooling. Top-level engineers (`go-engineer`, `python-engineer`, `typescript-engineer`, `web-engineer`) untouched
- **`writing-python` skill**: expanded "Verify Generated Code" with explicit retry loop (`ruff --fix` → format → `pyright` → repeat until green)
- **`testing-e2e` skill**: expanded Phase 3 with pass criteria, retry steps, and full-suite regression run
- **8 skills**: `TodoWrite` → `TaskCreate` / `TaskUpdate` / `TaskList` in frontmatter and prose. Per CC spec, `TodoWrite` is non-interactive/SDK only; interactive sessions use `Task*`
- **`linting-instructions` skill**: model `opus` → `sonnet` (rule-based regex linting doesn't need Opus reasoning)
- **`looking-up-docs` skill**: removed dead `WebSearch` and `mcp__perplexity-ask__perplexity_ask` (description explicitly excludes general web search)

### Notes

- All 9 plugins bumped to 1.7.1 to align with marketplace tag
- PR #6 (yogesh-tessl) closed without merge: the "frontmatter validation fix" was based on a third-party Tessl validator, not the Claude Code spec — which explicitly accepts both YAML lists and space-separated strings for `allowed-tools`. Useful prose changes (verify loops) cherry-picked manually

## [1.9.1] - 2026-05-03

## [1.7.0] - 2026-04-17

### Added

- **Private mirror support**: `scripts/rewrite-mirror.py` rewrites plugin manifests (repository URLs, homepage links, plugin names) for private GitHub mirrors — configurable per-mirror name maps in `MIRROR_NAMES`
- **Mirror sync workflow**: `.github/workflows/rewrite-mirror.yml` auto-rewrites manifests on push to mirror repos; condition-gated on `github.repository` to skip the source repo; commits with `[skip ci]` to prevent trigger loops

### Changed

- **Plugin manifests**: All `plugin.json` and `marketplace.json` files enriched with full metadata — `author.email`, `author.url`, `homepage` URLs, expanded `keywords` arrays across all 9 plugins
- **`make push`**: Simplified to plain dual-push (`origin` + mirror remotes); CI on mirror repos handles manifest rewrites automatically

## [1.9.1] - 2026-05-03

## [1.6.3] - 2026-04-16

### Added

- **`coding` skill**: Language-agnostic process discipline for all implementation tasks — surfaces assumptions before coding, defines verifiable success criteria first. Complements writing-go/python/typescript/web with process guardrails. Auto-activates on implement/write/create/build/add/develop intent; wired into go-engineer, python-engineer, typescript-engineer, web-engineer agents.
- **`smart-lint.sh` skip gate**: Skip auto-linting via `SKIP_LINT=1 <command>` (transient) or `.nolint` file in project root (persistent, add to `.gitignore`). Useful when editing repos you don't own and want to avoid auto-formatting side-effects.

## [1.9.1] - 2026-05-03

## [1.6.2] - 2026-04-12

### Fixed

- **test-runner.sh**: Exit 0 (informational) instead of exit 2 (blocking) when no test framework found — prevents spurious "Claude must fix" errors for unknown project types, missing pytest, or missing cargo
- **documenting-code**: Phase 5 independently verifies changes via `git diff --stat` instead of trusting agent self-report
- **reviewing-cc-config**: Slimmed from 447→237 lines (−47%); agents read RUBRIC.md directly instead of inline rules; added cross-check step; RUBRIC.md now required (no silent fallback)
- **exploring-repos**: Removed unused Read/Grep/Glob from `allowed-tools`

### Changed

- **Model routing** (per Anthropic system cards): `go-impl`, `go-qa`, `py-impl`, `py-qa`, `ts-impl`, `ts-qa` downgraded opus→sonnet (checklist review, 3–5× cost reduction); `go-docs`, `py-docs`, `ts-docs`, `web-docs` upgraded haiku→sonnet (semantic doc quality)
- **Skill descriptions**: Added trigger phrases and NOT-for exclusions to `looking-up-docs`, `researching-web`, `writing-web`, `reviewing-code` for cleaner routing
- **skill-enforcer.sh**: Added negative patterns for 3 overlapping pairs (code/config review, docs/research, web/typescript) — all disambiguation tests pass

## [1.9.1] - 2026-05-03

## [1.6.0] - 2026-04-07

### Added

- **`reviewing-cc-config` skill**: Review Claude Code configuration (skills, agents, hooks, CLAUDE.md, commands) for context efficiency, signal density, and anti-patterns — derived from Anthropic's "Effective Context Engineering for AI Agents" and Claude Code best practices documentation
- Co-located `RUBRIC.md` with 16 review rules across 4 categories: Context Budget (CB-\*), Signal Density (SD-\*), Architecture (AR-\*), Anti-Patterns (AP-\*)
- Spawns up to 4 parallel review agents per component type with token-capped structured output
- Skill-enforcer trigger patterns for "review config", "config review", "context review", "review skills/agents/hooks"
- Skill count: 31 → 32 (dev-tools: 14 → 15)

## [1.9.1] - 2026-05-03

## [1.5.0] - 2026-04-03

New skill: explore public GitHub repositories via DeepWiki AI-generated documentation.

### Added

- **`exploring-repos` skill**: AI-powered exploration of 30,000+ public GitHub repositories via DeepWiki MCP — understand architecture, design patterns, component relationships, and cross-repo comparisons without cloning
- Three DeepWiki MCP tools: `read_wiki_structure` (topic index), `read_wiki_contents` (full wiki), `ask_question` (semantic Q&A with multi-repo support)
- GitHub CLI (`gh`) fallback strategy for repos not indexed by DeepWiki — `gh repo view`, `gh api`, `gh search code` work for any public repo
- Tiered fallback chain: DeepWiki → GitHub CLI → Context7 → Perplexity → local clone
- Clear DeepWiki vs Context7 decision table (architecture understanding vs API references)
- Skill-enforcer trigger patterns for "explore repo", "deepwiki", "repo architecture", "how does owner/repo work"

## [1.9.1] - 2026-05-03

## [1.4.0] - 2026-04-02

AGENTS.md adoption and CC-first rebrand.

### Added

- **AGENTS.md generation**: `scripts/generate-agents-md.py` builds `AGENTS.md` from `flat/skills-codex/` with categorized skill tables — compatible with 20+ AI coding tools via the Linux Foundation AGENTS.md standard
- `make agents-md` and `make validate-agents-md` targets
- AGENTS.md badge in README
- Installation section for AGENTS.md-compatible tools (GitHub Copilot, Cursor, Windsurf, Devin)
- Tests for AGENTS.md generator (16 tests)

### Changed

- **Rebranded** from "cross-platform collection" to "Claude Code plugin suite with portable skill export"
- README tagline, badges, section headers, and Platform Support table updated to CC-first framing
- "Cross-Platform Architecture" section renamed to "Skill Export Architecture"
- Codex/Gemini badges changed from "compatible" to "skill_export"
- `.claude-plugin/marketplace.json` description updated
- `gemini-extension.json` description updated

### Fixed

- GEMINI.md skill drift: added 4 missing skills (`evolving-config`, `learning-patterns`, `linting-instructions`, `using-gemini`) — now lists all 29 skills

## [1.9.1] - 2026-05-03

## [1.3.0] - 2026-04-02

Cross-platform plugin support for OpenAI Codex CLI and Google Gemini CLI.

### Added

- **Codex CLI support**: `.codex-plugin/plugin.json` manifests for all 9 plugins, `.agents/plugins/marketplace.json` Codex marketplace
- **Gemini CLI support**: `gemini-extension.json` at repo root and per-plugin, `GEMINI.md` context file, `skills/` symlink for Gemini skill discovery
- **Platform-aware skill overlay system** (`scripts/generate-overlays.py`):
  - Three-tier skill classification: GREEN (15 shared), YELLOW (8 auto-stripped), RED (6 hand-authored)
  - CC-specific frontmatter stripping for all non-Claude platforms
  - `<!-- CC-ONLY: begin/end -->` body sentinel markers for section stripping
  - Platform preamble injection with agentic anchors for o3/codex-1 and Gemini models
- 6 hand-crafted `SKILL.codex.md` overlays optimized for o3/codex-1 instruction following: reviewing-code, fixing-code, improving-tests, brainstorming-ideas, deploying-infra, testing-e2e
- `skills-codex/` build output directories in all 9 plugins (29 platform-optimized skills)
- `flat/skills-codex/` symlinks for cross-tool access
- `make overlays` and `make validate-overlays` targets
- Codex CLI and Gemini CLI badges in README
- Installation guides for all 3 platforms in README
- Multi-platform manifest templates in CONTRIBUTING

### Fixed

- smart-lint.sh: skip symlinks in markdown formatting (prettier errors on symlinked .md files)
- CI: run overlay build before validation to handle cross-Python serialization
- CC plugin versions synced from 1.2.0 to 1.2.2

### Changed

- All 9 `.codex-plugin/plugin.json` skills pointer: `./skills/` → `./skills-codex/`
- Codex and Gemini get platform-optimized skills instead of CC source
- README structure diagram expanded to show dual-manifest layout
- CONTRIBUTING directory structure shows all 3 platform manifests

## [1.9.1] - 2026-05-03

## [1.2.2] - 2026-04-01

Documentation accuracy fixes for README.

### Fixed

- Agent model table: engineers were listed as opus but are actually sonnet
- Add 4 missing skills to user-invocable table (analyzing-usage, learning-patterns, linting-instructions, using-git-worktrees)
- Move learning-patterns and using-git-worktrees from auto-activated to user-invocable
- Add playwright-skill to auto-activated table, pdf-parser to agents table
- Update dev-tools skill count: 13 → 14
- Narrow linting-instructions enforcer triggers to skill/agent authoring context
- Clarify linting-instructions description: references Anthropic model cards

## [1.9.1] - 2026-05-03

## [1.2.1] - 2026-04-01

System card-derived instruction hardening for all agents and skills.

### Added

- `linting-instructions` skill: model-based prompt review against system card rules
- `scripts/lint-instructions.py`: advisory regex linter with uv inline deps
- `docs/instruction-lint-rules.md`: 12 rules (6 universal, 3 opus, 3 sonnet) with citations
- `make lint-instructions` target (advisory, doesn't fail CI)
- Skill-enforcer trigger for linting-instructions

### Fixed

- Opus agents (6): add efficiency constraints, tool failure handling, grounding, read-only clauses
- Sonnet agents (24): add anti-eagerness clauses, scope locks for review agents
- `infra-engineer`: add destructive action safety for cloud CLI commands
- `docs-keeper`: add write scope ceiling for Edit/Write/MultiEdit tools
- `web-engineer`: add scope boundaries, failure handling, workflow structure
- `web-docs`: add "Run Tooling First" section (was only doc agent missing it)
- `managing-infra`: add mandatory dry-run before terraform/kubectl/helm apply
- Writing skills (4): add verify-after-generate with build/lint commands
- `committing-code`: add secrets detection guard for .env/pem/credentials
- `documenting-code`, `improving-tests`, `debating-ideas`: add failure handling

### Changed

- Skill count: 29 → 30 (new linting-instructions in dev-tools)
- All instruction fixes derived from Claude Opus 4.6 and Sonnet 4.6 system cards

## [1.9.1] - 2026-05-03

## [1.9.1] - 2026-05-03

## [1.1.1] - 2026-03-31

Full repository review and cleanup.

### Fixed

- Broken specctl test path after plugin restructuring (10 test failures)
- Ruff config referencing deleted `scripts/ce` (linter was scanning nothing)
- Plugin version mismatch (all plugin.json now match marketplace 1.1.1)
- Skill-enforcer missing 4 user-invocable skills
- `learning-patterns` skill name mismatch (was `learn`, now matches directory)
- CI gate not detecting cancelled job state
- README skill counts (26 → 27)

### Added

- Per-plugin README.md for all 9 plugins
- Makefile with lint, test, validate, fmt, flat, ci, setup, release targets
- CONTRIBUTING.md with plugin authoring guide and PR checklist
- Pre-commit hook running full CI pipeline
- Release tag script with automatic version bumping
- CI badge, version badge, and project narrative in README
- Dependabot pip ecosystem tracking
- `using-gemini` skill documented in README

### Changed

- Replaced monolithic GUIDE.md with per-plugin READMEs + expanded project README
- CI and release workflows now use Makefile targets
- All lint/test jobs run unconditionally on push to master
- Dependabot frequency: monthly → weekly

### Removed

- GUIDE.md (split into per-plugin READMEs)
- Orphaned root files: claude-powerline.json, MCP_Sequential.md, .claude-hooks-config.sh, .claude-hooks-ignore
- install-tools.sh (user-specific, not marketplace-related)

## [1.9.1] - 2026-05-03

## [1.1.0] - 2026-03-30

Restructured as a 9-plugin marketplace for community sharing.

### Added

- MIT LICENSE file
- Marketplace metadata (description, version, categories, tags)
- Plugin-level `plugin.json` manifests for all 9 plugins

### Changed

- Restructured from flat config into 9 installable plugins
- 26 skills, 34 agents, 9 hooks, 9 commands across all plugins
- Updated README with correct installation syntax per official plugin docs
- Updated GUIDE with plugin-relative paths and companion tool notes

## [1.9.1] - 2026-05-03

## [1.0.0] - 2026-02-28

Initial versioned release of the Claude Code configuration.

### Added

- 23 skills: brainstorming, committing, debating, deploying-infra, documenting,
  evolving-config, fixing, improving-tests, learning-patterns, looking-up-docs,
  managing-infra, refactoring, researching-web, reviewing, searching,
  testing-e2e, using-cloud-cli, using-git-worktrees, using-modern-cli,
  writing-go, writing-python, writing-typescript, writing-web
- 14 agents for Go, Python, TypeScript, web, infrastructure, and planning
- Spec-driven development system (specctl + spec skills)
- CI workflow with config validation, linting, and tests
- Global CLAUDE.md with universal development practices
- Project CLAUDE.md with config-repo-specific guidance
- Git hooks: gitleaks pre-commit, enforcer post-tool-use
