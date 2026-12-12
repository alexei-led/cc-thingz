# C# /.NET Testing

Use the project's framework (xUnit, NUnit, or MSTest); do not switch in scoped work.

```bash
dotnet test path/to/Tests.csproj --filter "FullyQualifiedName~OrderServiceTests"
dotnet test path/to/Tests.csproj
dotnet test path/to/App.sln
```

- Edit loop: the nearest test project with a `--filter`. Run the solution when the change crosses projects.
- Parameterize case matrices with the framework's style (`[Theory]`, `[TestCase]`, `[DataRow]`).
