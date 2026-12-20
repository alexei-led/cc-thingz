# cc-thingz — Coding Companion

Portable skills, agents, and typed hooks for Pi, Claude Code, Codex CLI, Cursor, and Grok. Agent Bundler (`agbun`) renders them from `src/` into per-target packages under `dist/`.

Follow `writing-style` for generated text, `documenting-code` for docs, and `writing-skills` for instruction files; `make lint-instructions` is an advisory check for the last.

## Build and check

```bash
make build    # render dist/ and root manifests with Agent Bundler
make fmt      # auto-fix Ruff, the configured JS formatter, and shfmt
make check    # fail on generated drift without rewriting dist/
make ci       # lint + validate + check + test + test-ts
```

- `make build`, `make check`, and `make ci` need the sandbox disabled: the uv cache at `~/.cache/uv` is restricted in the Claude Code sandbox.
- `make build` needs the `agbun` version pinned in `.agentbundler-version`; `scripts/setup/install-agbun.sh` installs it.
- Commit regenerated `dist/` and root manifests together with the `src/` change.
- Run the checks that cover what you changed and report any that did not run; PR CI runs the full suite.

## Where things live

- `src/skills/<name>/SKILL.md` — vendor-neutral skill body, with `references/` and `scripts/` beside it.
- `src/agents/<name>.md` — vendor-neutral role bodies.
- `src/hooks/<name>/` — typed hook assets; `src/hooks/UNSUPPORTED.md` records per-target boundaries.
- `src/plugins/pi/` — Pi-native extension trees and the Pi compatibility runner.
- `src/.agentbundler/packages/*.json` — package membership and metadata.
- `agentbundle.json` — targets and package composition.
- `dist/` — generated output; never edit it by hand.
- `docs/` — contributor docs: [Agent Bundler gaps](docs/agentbundler-gaps.md), [Pi package](docs/pi-extensions.md), [skill evals](docs/skill-evals.md).
- `tests/` — pytest, Bats, Pi extension tests, and `tests/skill-evals/` eval suites.

## Targets and overlays

Skills and hooks render to all enabled targets unless restricted; target differences live in JSON sidecars beside the asset. Base `SKILL.md` and `src/agents/*.md` stay vendor-neutral: `make validate` rejects Claude-only tokens there. Sidecar fields, `bodyPatch` modes, compiled output paths, and the Claude-only token rule are in [CONTRIBUTING.md](CONTRIBUTING.md#overlays).

## Agents

- `engineer` — read, write, execute; the only mutator. Claude, Pi, and Grok.
- `reviewer` — read-only evaluator for review, audit, code location, and planning. Claude, Codex, Pi, Cursor, and Grok.
- `runner` — read-only utility lane for bounded lookups. Same targets as reviewer.
- `advisor` — read-only verdict, ranked risks, next actions. Pi only; Claude Code has a built-in advisor.

Keep `engineer` the sole mutator. Keep shipped agents and skills model-agnostic: no model versions, provider, routing, or effort metadata, and a model family only where its behavior differs (`make lint-instructions` flags versions); users set model policy in their session or router. Per-target envelope enforcement: [CONTRIBUTING.md](CONTRIBUTING.md#agents). Cross-tool routing policy belongs in the chezmoi-managed top-level `CLAUDE.md`, not here.

## Repository rules

- Deleting, renaming, or merging a skill also updates `tests/skill-evals/**`, package JSONs, tests, and README mentions.
- Reuse existing checks. Extend a test only for a credible failure the suite misses. Exercise the consumer, not the wording of a skill or the contents of its config.
- Python tooling runs through `uv`.

## Releases

- Do not run `gh release create` or `gh release edit` here. Pushing the annotated tag is the only way to publish: `.github/workflows/release.yml` creates the GitHub release.
- Prepare, finalize, and notes-only repair steps: [CONTRIBUTING.md](CONTRIBUTING.md#releases).
