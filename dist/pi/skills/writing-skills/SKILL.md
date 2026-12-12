---
{"description":"Create, split, slim, or rewrite repository skills, and lint, audit, review, or score AI-facing instruction files (SKILL.md, AGENT.md, AGENTS.md, CLAUDE.md, prompts, rules). Use when adding a new `src/skills/\u003cname\u003e/` skill, editing a skill description, frontmatter, references, overlays, or plugin placement, tightening routing between neighboring skills, or reviewing instruction quality. NOT for broad agent/package config audits; use evolving-config. NOT for ordinary docs; use documenting-code. NOT for engineering messages; use writing-style. NOT for application code review; use reviewing-code.","name":"writing-skills"}
---
<!-- Pi platform guidance -->
<!-- Use installed tool names. Discover callable tools before batching independent calls in codemode; model-only UI/orchestration tools must be called directly. -->
<!-- Read required skill/instruction files through direct read when exposed or through Code Mode. If an optional pruning extension is installed, verify its output protection semantics; do not assume nested-path protection. Code Mode composes calls; subagents or controllers own durable workflows. Async subagents notify natively: yield rather than poll. -->


# Writing Skills

Create or reshape a skill so it loads at the right time, gives the model the
result and the finish line, and ships intact to every target. The same rules
apply to agent bodies and other AI-facing instruction files, and the review
step checks against them.

Done when the skill meets the shape and writing rules below, the rendered Claude
skill still holds the base body and its reference links, and the relevant
build/test/lint checks pass on what you changed, or you name each check that did
not run and why.

Without write access, return proposed changes (file, change, reason) instead of
applying them.

## References

- `references/skill-principles.md` — read when choosing invocation mode,
  splitting or merging skills, or pruning a long skill.
- `references/repo-conventions.md` — read before touching package JSON,
  overlays, target-only tokens, generated output, or evals in this repo.
- `references/review.md` — read when linting, auditing, or reviewing an
  instruction file.

## Shape

These follow the agentskills.io specification. `make lint-instructions` checks
the name (kebab-case, at most 64 characters, matching the directory), the
description length (at most 1024 characters), the 500-line body budget, caps
emphasis, and verification or think-harder rituals.

- `description`: says what the skill does, when to use it, and what it is NOT
  for, naming the neighbor skill to use instead. One trigger per branch; no
  synonym piles.
- Conditional detail lives in `references/`, linked directly from `SKILL.md`
  with when to read it. No reference chains.
- Deterministic operations live in `scripts/`, not in prose.
- The skill is self-contained: name another skill when handing off, but do not
  link into its files.

## Writing rules

- State the result, the constraints, and what done means. Number steps only
  where order is a real constraint: safety gates, deterministic tooling, apply
  flows.
- Cut what the model already knows: language idioms, textbook debugging, what a
  commit or test is, "read the code first".
- Keep what is local, non-obvious, opinionated, version-gated, or costly to
  rediscover.
- Hard constraints are short and explicit and may be negative: secrets,
  destructive commands, prod apply, release publishing, external actions. Write
  preferences as positive statements.
- Name the actor, trigger, action, and result where ambiguity changes behavior.
  Use one term per concept and explicit referents. Shortening must preserve
  conditions, exceptions, safety limits, and uncertainty.
- State each rule once. The body does not restate the description's NOT-for
  list. Required checks appear once; after they pass, repeat them only after a
  change or failure.
- Do not set model, provider, routing, or effort in shipped skill or agent
  metadata. Let the session or user-configured router select them.
- Headers, lists, and code blocks carry structure. Use a table when it is the
  clearest form.
- Specify an output shape only when a consumer parses it or when readers
  need consistent state, evidence, or next actions.
- A skill that changes code ends with the done line below instead of long
  verification or final-response sections. A skill that may run in a read-only
  role carries the read-only line.

```text
Done when the relevant build/test/lint checks pass on what you changed, or you name each check that did not run and why.
Without write access, return proposed changes (file, change, reason) instead of applying them.
```

## Overlays

Keep the base `SKILL.md` vendor-neutral. For target-only content, end the base
with a short neutral heading such as `## Platform additions` and one generic
sentence, then patch that heading from `.agentbundler/targets/<target>.json`
with `bodyPatch.mode: "sections"`. Use `mode: "replace"` only for a deliberate
full fork: it discards the whole base body, including its reference links.
`references/repo-conventions.md` has the patch mechanics.

## Review

To lint, audit, or review an instruction file, follow
[references/review.md](references/review.md). The advisory linter is
`scripts/lint-instructions.py`, run through `make lint-instructions`.

## Report

Summarize the changes, routing decisions, and checks; name any follow-up.
