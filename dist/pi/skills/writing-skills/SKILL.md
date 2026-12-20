---
{"description":"Create, simplify, or review skills, overlays, and AI instructions such as AGENTS.md. For package audits use evolving-config, for project docs documenting-code, and for code review reviewing-code.","name":"writing-skills"}
---

# Writing Skills

Make the skill discoverable for the right task and keep its instructions
specific to that task. Check that the rendered skill retains its body and
links, and report any gaps in the relevant project checks.

## References

- `references/skill-principles.md` — read when choosing invocation mode,
  splitting or merging skills, or pruning a long skill.
- `references/repo-conventions.md` — read before touching package JSON,
  overlays, target-only tokens, generated output, or evals in this repo.
- `references/review.md` — read when linting, auditing, or reviewing an
  instruction file.

## Shape

- Describe the task in the user's terms. Distinguish neighboring skills only
  where the choice is ambiguous. No fixed trigger phrase is required.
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
  commit or test is, "read the code first". Cut think-carefully exhortations,
  verification rituals, emphasis boosters, and standing delegation lines.
- Keep what is local, non-obvious, opinionated, version-gated, or costly to
  rediscover.
- Hard constraints are short and explicit and may be negative: secrets,
  destructive commands, prod apply, release publishing, external actions. Each
  absolute rule states its scope and reason. Write preferences as positive
  statements.
- Name the actor, trigger, action, and result where ambiguity changes behavior.
  Use one term per concept and explicit referents. Shortening must preserve
  conditions, exceptions, safety limits, and uncertainty.
- State each rule once. Repeat checks only when a change or failure warrants it.
- Do not set model, provider, routing, or effort in shipped skill or agent
  metadata. Let the session or user-configured router select them.
- Headers, lists, and code blocks carry structure. Use a table when it is the
  clearest form.
- Specify an output shape only when a consumer parses it or when readers
  need consistent state, evidence, or next actions.
- For code changes, state the behavior that proves success. Avoid prescribing
  a test count, coverage target, or a sequence of checks without a reason.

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
