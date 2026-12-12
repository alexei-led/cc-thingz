---
{"description":"Write, rewrite, or update project docs from implementation facts - README front pages, user guides, configuration references, architecture docs, evaluations, agent instructions, and code comments. Use when writing or improving project docs for clarity, concision, accuracy, or useful visuals, or when code changes make docs stale. NOT for release preparation or release notes (releasing-code), external library docs (looking-up-docs), engineering messages (writing-style), scoring instruction files (writing-skills), or ADRs unless explicitly requested.","name":"documenting-code"}
---
<!-- Pi platform guidance -->
<!-- Use installed tool names. Discover callable tools before batching independent calls in codemode; model-only UI/orchestration tools must be called directly. -->
<!-- Read required skill/instruction files through direct read when exposed or through Code Mode. If an optional pruning extension is installed, verify its output protection semantics; do not assume nested-path protection. Code Mode composes calls; subagents or controllers own durable workflows. Async subagents notify natively: yield rather than poll. -->


# Documenting Code

Turn implementation facts into docs that a named reader can use. Every claim in
the result matches the code, and every visual renders cleanly.

## Pick the mode

- **Update**: a code change made docs stale. Change the smallest set of docs.
  Done when each changed behavior is documented where its reader looks, and
  nothing unrelated changed.
- **Overhaul**: the user asks to rewrite, restructure, or improve a doc set, for
  example a README front page, guides, or an architecture doc. Done when:
  - each doc has one reader and one job, and each fact has one owner
  - every claim matches the code, and every visual passes its render check
- A named doc or a named change is enough scope; start work. Ask only when the
  request names neither, with one question and these options: auto-detect from
  recent changes, README, API docs, or the full doc set.

## Readers

Decide the reader before writing.

- **Human**: short text. Use a diagram, table, or chart when it
  answers a question faster than prose. Load `references/doc-set.md` only for
  doc-set structure or Overhaul mode, and `references/visuals.md` only when
  changing diagrams or charts. For strict Simplified Technical English, use the
  `simple-english` skill when installed.
- **Agent** (AGENTS.md, CLAUDE.md, skills, prompts): terse operational text with
  exact contracts. No diagrams. To score or lint instruction files, use
  `writing-skills`.
- **Code**: comments and docstrings state contracts, invariants, side effects,
  errors, and non-obvious decisions. Delete comments that restate the code.
  Load `references/code.md` for shared comment rules and per-language doc
  checks.

## Workflow

1. Scope from the request and the changed files (`git diff --name-only`), and
   list the docs that cover them with the reader and job of each. In Overhaul
   mode, write the ownership map from `references/doc-set.md` before editing.
2. Read the code, tests, and configuration each doc describes. When docs and
   code conflict, update the docs to the code and report the conflict, unless
   the user says the doc is the intended contract.
3. Write. Keep one owner per fact and link to it from the other docs. Replace
   adjectives with measured facts.
4. Check changed claims against their source; use `references/claims.md` for
   configuration, API, or measured-performance claims. Generate sample output
   when changing examples. Mark unconfirmed claims and say where you looked.
5. If visuals changed, load `references/visuals.md`, render them, and inspect
   the images.
6. Run the gate once, and again only after further edits.

## Gate

Run the bundled scripts on the changed docs from the project root.
`<skill-dir>` is the directory that contains this SKILL.md, as the host
reports it. Do not use a `scripts/` directory of the project instead.

```bash
python3 <skill-dir>/scripts/check-links.py <files or dirs>   # relative links and #anchors
bash <skill-dir>/scripts/render-mermaid.sh <files or dirs>   # renders each Mermaid block to PNG
python3 <skill-dir>/scripts/prose-lint.py <files or dirs>    # advisory plain-language lint
```

- Open the rendered images. A diagram that parses can still have a bad layout.
- Also run the repo's own docs checks, for example `markdownlint-cli2` or a
  `make` docs target, when they exist.
- Run documented commands and examples when practical.

Done when the gate and the repo's docs checks pass on the changed docs, or you
name each check that did not run and why.

## Rules

- No speculative, future, or dead behavior.
- History (decision dates, "agreed with", replaced designs) belongs in git or
  the changelog, not in design docs.
- No secrets, tokens, private paths, or internal hosts.
- Generated docs: edit the source and run the generator.
- No ADRs or `docs/adr/` changes unless explicitly requested.
- Do not commit, push, or publish unless the user asks.

## Output

Report the mode, each updated file with what changed and its reader, facts moved to an owner doc (overhaul only), what you checked (claims against source with unconfirmed ones named, visuals rendered, gate results), and remaining issues. Quote a failed check in the issues.

## Failure handling

- No stale docs found: say so and list what you checked.
