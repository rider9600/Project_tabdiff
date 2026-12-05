# Build the report and presentation

The submission includes the [report PDF](../report/main.pdf), the [Beamer PDF](../presentation/presentation.pdf), and the [slide-by-slide notes](../presentation/speaker-notes.md). The source directories contain the main LaTeX files. Their tables and figures are read from the tracked results, including one canonical Adult reproduction figure.

Use a LaTeX installation with `pdflatex`, Beamer, and the packages declared by the source documents. From the repository root in PowerShell, run:

```powershell
$tabdiffBuild = (New-Item -ItemType Directory -Force workspace/build).FullName
$targets = @{ report = 'main.tex'; presentation = 'presentation.tex' }
foreach ($source in @('report', 'presentation')) {
    $output = (New-Item -ItemType Directory -Force (Join-Path $tabdiffBuild $source)).FullName
    Push-Location $source
    try {
        for ($pass = 1; $pass -le 2; $pass++) {
            pdflatex -interaction=nonstopmode -halt-on-error -file-line-error "-output-directory=$output" $targets[$source]
            if ($LASTEXITCODE -ne 0) { throw "LaTeX failed for $source." }
        }
    } finally {
        Pop-Location
    }
}
```

The new PDFs and auxiliary files appear in `workspace/build/report/` and `workspace/build/presentation/`. Keep intermediate build files in that directory so both passes use the same reference data.
