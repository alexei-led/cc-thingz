# C# /.NET Linting

Run the project's configured linters; the smart-lint hook runs them per edit where installed.

- Run `dotnet build` when formatting alone cannot prove the change, and after edits to `.csproj`, `.props`, or `.targets`.
- Run the broader solution build before finishing when the change touches shared props, targets, package references, or public contracts.
- Keep nullable, analyzer, and `TreatWarningsAsErrors` policy intact unless the task changes that policy. Fix warnings at the source with null checks or pattern matching, not `#pragma` or suppression attributes.
