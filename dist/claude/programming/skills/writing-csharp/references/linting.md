# C# /.NET Linting

- Run `dotnet build` after edits to `.csproj`, `.props`, or `.targets`, and the solution build when shared props, targets, package references, or public contracts change.
- Keep nullable, analyzer, and `TreatWarningsAsErrors` policy intact unless the task changes that policy. Fix warnings with null checks or pattern matching, not `#pragma` or suppression attributes.
