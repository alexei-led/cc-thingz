# C# /.NET Testing

```bash
dotnet test path/to/Tests.csproj --filter "FullyQualifiedName~OrderServiceTests"
dotnet test path/to/Tests.csproj
dotnet test path/to/App.sln
```

- Edit loop: the nearest test project with a `--filter`. Run the solution when the change crosses projects.
- Parameterize case matrices (`[Theory]`, `[TestCase]`, `[DataRow]`).
