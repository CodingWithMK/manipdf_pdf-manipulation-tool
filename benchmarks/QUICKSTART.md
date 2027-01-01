# Test and benchmark ManiPDF from PowerShell

Run these commands from the repository root. You need Python 3.12 or later
and uv. The benchmark scripts run from the checkout, separately from the
installed `manipdf` command.

## 1. Choose a PDF

Replace the example path with one trusted local PDF. Keep the quotes for
spaces. The runner reads only the PDF you specify and works on a copy.

```powershell
uv sync --locked
$python = ".\.venv\Scripts\python.exe"
$pdf = ".\your document.pdf"
$pages = (1..20) -join ','
& $python benchmarks/run.py --input $pdf --pages $pages --dry-run
```

The dry run lists eligible cases, skips and estimated disk use. Shorter PDF?
Change 20 to its page count. To test the entire document, remove
`--pages $pages` from every command. A subset can omit document-level features.

## 2. Run a quick check

```powershell
& $python benchmarks/run.py --input $pdf --pages $pages --cases extract,rotate
$LASTEXITCODE
```

This runs two operations once through each layer. Remove `--cases extract,rotate`
to run all applicable operations and workflows. Allow extra time and disk
space for image conversion. Add `--timeout 600` for slow operations.

For the repository's automated tests, run `uv run --locked pytest -q`.
The PDF you select above belongs to the benchmark runner. The ordinary test
suite uses its own fixtures.

## 3. Measure a baseline

Keep the same PowerShell session. Set the suite to `all`, `core`, `cli` or
`gui`. The example excludes one warmup and measures three rounds.

```powershell
$common = @('--input', $pdf, '--pages', $pages, '--cases', 'extract,rotate',
            '--suite', 'all', '--mode', 'benchmark', '--repeat', '3')
& $python benchmarks/run.py @common --output-dir benchmark-results/before
```

Copy the **Saved** path printed at the end. You can reopen the table without
the PDF or another benchmark. Replace the placeholder below with your path.

```powershell
$before = "benchmark-results\before\<run-folder>\Summary.json"
& $python benchmarks/report.py $before
```

## 4. Compare after a change

Repeat on the same machine under similar load. You can also repeat immediately
to see natural variation. Replace the second placeholder with the new Saved path.

```powershell
& $python benchmarks/run.py @common --output-dir benchmark-results/after
$after = "benchmark-results\after\<run-folder>\Summary.json"
& $python benchmarks/report.py $after --baseline $before
```

Each path can also be the folder containing `Summary.json`. Older HTML-only
runs need a fresh baseline. The comparison checks the source hash, selection,
suite and case set, mode, repetitions, timeout, operating system and Python
version. Keep dependencies and hardware consistent yourself. The revision
identifies Git HEAD and cannot distinguish uncommitted edits.

## 5. Read the table

| Column | Meaning |
|---|---|
| Layer/case | For example, `cli/rotate` tests rotation through a fresh CLI process |
| Time / Prior time | Current and baseline median elapsed milliseconds, excluding validation |
| Change | Negative is faster. Going from 100 ms to 80 ms shows `-20.0%`. |
| Status / Prior | Current and baseline outcomes. Check failures before comparing speed. |
| `-` | Missing or failed samples, or a zero baseline for a percentage |

Core calls PDF functions directly. CLI includes interpreter startup. GUI drives
real widgets offscreen and includes window setup and screenshots. Compare each
layer against itself. Small changes may be noise.

Exit code **0** means success, **1** a failed check, **2** invalid input or an
interruption, and **3** review, skip or blocked cases. A REVIEW passed automated
checks but needs a visual check. Review the progress log for warmup failures.
Open `Report.html` next to the summary for visual samples. Keep the folder private.
The HTML and example files can contain original content. The summary contains a
document fingerprint, timings and run metadata, without document text or passwords.

See the [runner reference](README.md) for stress testing, retained files and
validation limits. The older `compare.py` script targets a fixed historical fixture.
