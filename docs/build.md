# Build the report and presentations

The two submission files are the [combined report](../report/main.pdf) and [combined presentation](../combined_presenta.pdf). The [repository guide](README.md) lists the standalone and earlier versions.

| Output | LaTeX source | Compile from |
| --- | --- | --- |
| Combined report | [report/main.tex](../report/main.tex) | report/ |
| Combined presentation | [combined_presenta.tex](../combined_presenta.tex) | Repository root |
| Standalone Adult slides | [final.tex](../final.tex) | Repository root |
| Standalone T-Drive slides | [abhay_presentation.tex](../abhay_presentation.tex) | Repository root |
| Earlier joint Beamer deck | [presentation/presentation.tex](../presentation/presentation.tex) | presentation/ |

Use pdfLaTeX with Beamer and the packages declared in the sources. The builds read tracked figures and summary tables. Run this from the repository root in PowerShell.

```powershell
$repo = (Get-Location).Path
$build = (New-Item -ItemType Directory -Force (Join-Path $repo 'workspace/build')).FullName
$targets = @(
    @{ Name = 'report'; Directory = 'report'; Source = 'main.tex' }
    @{ Name = 'combined'; Directory = '.'; Source = 'combined_presenta.tex' }
    @{ Name = 'adult-slides'; Directory = '.'; Source = 'final.tex' }
    @{ Name = 'tdrive-slides'; Directory = '.'; Source = 'abhay_presentation.tex' }
    @{ Name = 'earlier-deck'; Directory = 'presentation'; Source = 'presentation.tex' }
)
foreach ($target in $targets) {
    $output = (New-Item -ItemType Directory -Force (Join-Path $build $target.Name)).FullName
    Push-Location (Join-Path $repo $target.Directory)
    try {
        for ($pass = 1; $pass -le 2; $pass++) {
            pdflatex -interaction=nonstopmode -halt-on-error -file-line-error "-output-directory=$output" $target.Source
            if ($LASTEXITCODE -ne 0) { throw "LaTeX failed for $($target.Source)." }
        }
    } finally {
        Pop-Location
    }
}
```

Each PDF and its auxiliary files appear in a named subfolder of workspace/build/. Both passes use that same directory to resolve references.
