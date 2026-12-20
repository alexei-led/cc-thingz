---
{"allowed-tools":["Read","Grep","Glob","Edit","Write","AskUserQuestion","Bash(git diff *)","Bash(git status *)","Bash(git log *)","Bash(python3 *check-links.py *)","Bash(bash *render-mermaid.sh *)","Bash(mmdc *)","Bash(rsvg-convert *)","Bash(markdownlint-cli2 *)","Bash(make lint-markdown)","Bash(make validate)","Bash(make check)"],"description":"Write or update project docs, README files, guides, diagrams, and code comments. For release notes use releasing-code, external API docs looking-up-docs, and instruction reviews writing-skills.","name":"documenting-code","user-invocable":true}
---

# Documenting Code

Write for a specific reader and task. Update the smallest set of docs that
covers the change. For a restructure, use [doc-set.md](references/doc-set.md)
to give each fact one home and link to it elsewhere.

- Base claims on the implementation. Flag uncertainty or conflicts with
  intended behavior. For config, API, and performance claims, see
  [claims.md](references/claims.md).
- For comments and docstrings, explain non-obvious contracts and decisions.
  See [code.md](references/code.md) for language-specific checks.
- Use diagrams or tables when they answer a question faster than text.
  See [visuals.md](references/visuals.md) when changing diagrams or charts.
  Keep agent instructions concise and operational.
- Edit generated docs at the source. Omit secrets, private paths and internal
  hosts. Change ADRs, commit, push, or publish only on explicit request.

## Verification

Use project docs checks that cover the change. When they leave a gap, use
these helpers from the installed skill directory on the affected files:

- Changed links or headings: `python3 <skill-dir>/scripts/check-links.py <paths>`.
  Include pages linking to renamed anchors.
- Changed Mermaid: `bash <skill-dir>/scripts/render-mermaid.sh <paths>`.
  Inspect the rendered images for layout problems.

Check changed claims against their source and run safe examples when
practical. Report any claim or visual you could not verify.
