# Reviewing instruction files

Read when linting, auditing, or reviewing an AI-facing instruction file
(SKILL.md, AGENT.md, AGENTS.md, CLAUDE.md, prompts, rules, agent-facing
references). Application code, package manifests (evolving-config), ordinary
docs, tests, and generated output are out of scope.

## Procedure

1. Resolve scope: a file, a directory, or a skill or agent name
   (`src/skills/<name>`, `src/agents/<name>.md`). For a directory, review the
   entrypoint plus the support files it links. With no scope, list likely
   entrypoints and ask one question before reviewing more than one skill or
   agent.
2. Run the linter on the scope and confirm or dismiss each warning:

   ```bash
   uv run python src/skills/writing-skills/scripts/lint-instructions.py <scope>
   ```

   If it cannot run, record `Lint: skipped (<reason>)` and continue.
3. Judge each file against its own job: a read-only reviewer needs different
   limits than an apply flow, and a reference file needs no routing
   description. Local project rules win over vendor guidance; report the
   conflict.
4. Report findings. Without write access, stop at the report.

## Checks

Each check passes or fails. The linter covers the mechanical ones; the rest
need judgment.

- Result: the file states the result, the constraints, and a testable done
  criterion. Steps are numbered only where order is a constraint.
- Routing: the description says what, when, and NOT-for with named neighbor
  skills; one trigger per branch.
- Consistency: each rule appears once; no conflict with the file's overlays,
  references, or neighboring skills.
- Hard constraints: risky actions (secrets, deletes, prod apply, publishing,
  releases, external actions) have a confirmation gate. Preferences are not
  phrased as prohibitions.
- Concision: no line restates what the model already knows, repeats another
  rule, or carries stale references to removed tools, paths, or models.
- Disclosure: conditional detail sits in references one level deep, each with a
  read-when condition; deterministic work lives in scripts.
- Portability: the base has no target-only tokens, model or provider metadata,
  or links into another skill's files; target additions live in overlays.
- Ambiguity: actors, referents, and overloaded terms are clear wherever they
  change behavior.

## Output

One entry per finding, ordered by consequence:

```text
<file>:<line> — <defect>. Consequence: <what goes wrong>. Fix: <change>.
```

Quote or locate the evidence for each finding; no evidence, no finding. End
with `No findings.` when every check passes. List skipped files and the reason.
A finding that causes wrong, unsafe, or unroutable behavior is a failure to
fix; wording polish is not a finding.
