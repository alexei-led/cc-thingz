---
{"allowed-tools":["Task","TaskOutput","TaskCreate","TaskUpdate","TaskList","Read","Grep","Glob","Edit","Write","AskUserQuestion","Bash(make *)","Bash(go *)","Bash(golangci-lint *)","Bash(pytest *)","Bash(ruff *)","Bash(npm *)","Bash(bun *)","Bash(bunx *)","Bash(uv run pytest *)","Bash(cargo *)","Bash(dotnet *)","Bash(./gradlew *)","Bash(./mvnw *)"],"argument-hint":"[diagnose|investigate] [team]","description":"Fix code defects with a reproducible feedback loop, root-cause diagnosis, minimal patch, regression test, and clean verification. Use when debugging, diagnosing, or resolving lint/test/build failures. NOT for test-suite cleanup without a production bug (use improving-tests), or code review findings without fixes (use reviewing-code).","name":"fixing-code","user-invocable":true}
---

# Fix and Diagnose Code

Fix the requested defect or failing gate, one verified root cause at a time.
This skill owns the defect evidence and regression contract; coding-posture
owns general debugging procedure.

## Rules

- Reproduce the failure when feasible. If it cannot be reproduced, patch only an evidenced contract violation, add regression coverage, and report the reproduction gap. Otherwise ask for the missing artifact rather than patching a guess. Ask before adding temporary instrumentation.
- No destructive git (hard reset, clean, force push, checkout over local changes) and no `--no-verify`.
- Never disable assertions, skip fast tests, lower lint severity, or ignore files to make a check pass or run faster. Clear caches only when a stale cache is the diagnosed cause.
- Fix the requested failure first; ask before expanding to unrelated failures.

## Outcome

- **Repro**: the fastest reliable failing signal, best a failing test at the behavior seam; otherwise a script, replayed payload, or small harness around the real path.
- **Root cause**: traced from the failing boundary to the first bad state or contract mismatch, with evidence (`file:line`, symptom, tool).
- **Regression test** at the seam where the user saw the bug, covering the root cause's class of inputs and states, not only the report. If only a shallow seam exists, say so rather than adding a fake-confidence helper test.
- Remove temporary probes or promote them to regression tests.
- Browser-only symptoms go to browser-automation unless a cheaper CLI or unit signal exists.

Done when the original repro passes, or its absence is reported with the
contract evidence and a passing regression test, and the build, test, and lint
checks covering the fix pass or each skipped one is named with its reason.
Without a repro, stop rather than patch when regression coverage is
unavailable.

## Report

Root cause with evidence, changes (`path:line — fix`), and each check with
pass, fail, or skipped and why. If blocked, name what is missing.

## Platform additions

### Arguments

`$ARGUMENTS` may include:

- `diagnose` or `investigate`: write the ranked hypotheses before any edit.
- `team`: spawn read-only `reviewer` agents to challenge the root cause before editing. Ask each for root cause, evidence, suggested fix, and confidence.

### Claude tools

- Ask for missing artifacts, access, or instrumentation approval with `AskUserQuestion`.
- Track fixes longer than two steps with `TaskCreate` and `TaskUpdate`.
