---
{"allowed-tools":["Task","TaskOutput","Read","Grep","Glob","Edit","Write","AskUserQuestion","Bash(make *)","Bash(go *)","Bash(golangci-lint *)","Bash(pytest *)","Bash(ruff *)","Bash(npm *)","Bash(bun *)","Bash(bunx *)","Bash(uv run pytest *)","Bash(cargo *)","Bash(dotnet *)","Bash(./gradlew *)","Bash(./mvnw *)"],"argument-hint":"[diagnose|investigate] [team]","description":"Diagnose and fix bugs or failing builds, tests, and lint checks. For test-suite cleanup use improving-tests; for findings without edits use reviewing-code.","name":"fixing-code","user-invocable":true}
---

# Fix and Diagnose Code

Trace the symptom to a cause. Reproduce it when practical with an existing
test, command, or input. If the failure is intermittent, use evidence such as
a trace and a violated contract. Ask for missing evidence rather than guessing.
Get approval for temporary instrumentation and remove it afterwards.

Fix the cause in scope. Preserve assertions, lint rules, hooks, and unrelated
work. Ask before expanding scope or taking destructive action.

A repro need not become a permanent test. Reuse the failing check. For a
plausible regression it misses, prefer extending an existing case. Add a test
only if it protects distinct behavior worth maintaining.

Verify the fix against the original symptom or contract. Broaden checks when
the impact or project rules warrant it. Report the cause, fix, and evidence,
including any gap in reproduction or verification.

## Platform additions

`$ARGUMENTS`: `diagnose` or `investigate` requests a diagnosis before edits.
For `team`, ask read-only `reviewer` agents to challenge the diagnosis.
