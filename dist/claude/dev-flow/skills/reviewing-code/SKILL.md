---
{"allowed-tools":["Task","Read","Grep","Glob","LS","Bash(git *)","Bash(gh pr *)","Bash(gh api *)"],"argument-hint":"[quick|deep] [team] [external]","context":"fork","description":"Review diffs, PRs, or files for concrete defects, risks, or needless complexity. For fixes use fixing-code; for test-suite cleanup use improving-tests.","name":"reviewing-code","user-invocable":true}
---

# Code Review

Report findings without editing. Score only on request. Use the requested scope. If unclear, ask
whether to review uncommitted changes, the branch diff, a PR, or named files.
If nothing changed, say so.

## Focus

Review correctness, security, and the behavior at risk. Trace callers when
needed. Flag a test gap only for a specific failure existing checks would
miss. Prefer extending a case to adding a test. Skip style enforced by tools.

- **Quick**: changed lines and direct context. **Deep**: follow affected
  contracts and failure paths across boundaries.
- **Simplify**: report only what can be deleted, replaced with a native
  feature, or shortened. Name the replacement and estimated net line savings.
- **Team** or **external**: only on request. Merge duplicate findings and
  mark unresolved disagreements. Never send private code to web search.
  Get approval before sharing it with a remote reviewer. Report unavailable
  reviewers. Use Revmux or Revdiff only when requested.

Use [the rubric](references/severity-rubric.md) for severity disputes, deep
reviews, or requested scores. For language-specific risks, consult only the
relevant note: [C#](references/csharp.md), [Go](references/go.md),
[Java/Kotlin](references/java-kotlin.md), [Python](references/python.md),
[Rust](references/rust.md), [TypeScript](references/typescript.md),
[Web](references/web.md).

## Findings

Lead with the highest impact. Give severity, `file:line`, a concrete failure
scenario, evidence, and the smallest fix. Separate uncertain risks from
confirmed defects. State any limits on scope or verification. If there are
no confirmed findings, say so.

## Platform additions

`$ARGUMENTS` may combine `quick` or `deep` with `team` or `external`.
A forked review cannot ask for scope. If unspecified, review uncommitted
changes if present, otherwise the branch diff against the default branch.
State the scope. Use read-only `reviewer` agents for an explicit team review.
