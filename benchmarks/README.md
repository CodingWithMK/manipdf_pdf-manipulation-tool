# Real PDF checks

Start with the [PowerShell quick start](QUICKSTART.md) for terminal reports and before-and-after comparisons.

Run these commands from the repository root with Python 3.12 or later. Use a
trusted PDF you have permission to process. Set `$pdf` to that one file. The
runner never searches for documents. Keep the file in place until it finishes.

```powershell
uv sync --locked
$pdf = ".\your-document.pdf"
uv run --locked python benchmarks/run.py --input $pdf --dry-run
uv run --locked python benchmarks/run.py --input $pdf --pages 1,2
uv run --locked python benchmarks/run.py --input $pdf --cases preview,extract,separate
uv run --locked python benchmarks/run.py --input $pdf --suite core --mode benchmark --cases preview,extract
uv run --locked python benchmarks/run.py --input $pdf --suite core --mode stress --cases preview --repeat 3
```

Use the two-page example only on documents with at least two pages. Omitting
`--pages` uses the whole PDF. A selected subset is a new PDF made from the
chosen pages, so it may lose document-level features. Never infer full-document
coverage from a subset. Use `--dry-run` with the same options before large runs.
The storage estimate budgets uncompressed pixels and may be much higher than
actual usage. It cannot guarantee space on complex files. If it exceeds free
space, reduce the page selection, cases, suites or repetitions.

## Options

| Flag | Behavior |
|---|---|
| `--input` | Required path to one trusted local PDF |
| `--suite` | `all` by default, or `core`, `cli`, `gui` |
| `--mode` | `quick` once, `benchmark` one warm-up then seven samples, `stress` 50 samples |
| `--repeat` | Set the measured sample count for benchmark or stress |
| `--pages` | Comma-separated one-based numbers in the desired order |
| `--cases` | Comma-separated case names from dry-run. Includes dependencies automatically. |
| `--timeout` | Positive seconds per worker action, default 180. Preflight and validation run separately. |
| `--output-dir` | Parent of unique run directories. Use benchmark-results inside the repo or a private directory outside it. |

## Interpreting a run

Open `benchmark-results/<run>/Report.html` locally. The report embeds a
before-and-after sample for each successful output and links to named PDFs.
Keep the folder private. The report includes source images, search targets
and the demo password for the encrypted PDF. Never publish a run.

Use `--pages ((1..20) -join ',')` in PowerShell for a 20-page check.
The first successful measured example is kept across Core, CLI and GUI.
The report lists timings and unavailable features separately for each layer.
Split and separate extraction keep individual PDFs. Rotation workflows keep
their final redacted documents. Image exports, GUI screenshots, temporary
inputs and repeated samples are discarded after reporting. The runner
checks the source hash before publishing results.

- PASS means all automated checks for that operation succeeded.
- REVIEW means a person must still inspect the output. Open linked files,
  check placement and compare surrounding text, images and page geometry.
- SKIPPED means a prerequisite or interface is missing. Office conversion
  requires a separate non-PDF input. Blank creation is tested independently. OCR needs local English
  language data. Scans may have no searchable text. The GUI lacks a zero-degree
  rotation option. CLI has no standalone preview.
- FAIL means an action or validation failed. BLOCKED names a missing prerequisite
  in the same workflow. Independent checks continue.

Exit codes are 0 for all checks passing, 1 for failures, 2 for invalid or
interrupted runs and 3 for completed runs with skips, review or blocked cases.
A successful dry run returns 0. Inspect warm-up errors even though they are
excluded from counts and timings.

## What is measured

Core calls the installed project functions. CLI launches a fresh Python process
and supplies arguments over stdin so search terms stay out of process listings.
GUI drives real offscreen Qt controls with file dialogs redirected into the run
directory. GUI timings include window setup and screenshot capture. The app
uses one worker process per suite, restarting on failure. Adapter timing excludes post-operation validation.
The runner checks split and reassembly, password rejection and round-trip
decryption, image conversion and reconstruction, overlay and comparison, and
rotation followed by editing and redaction. It looks for distinct searchable
Latin words in the selected pages. Mask checks compare rendered black regions
to original match locations and check text removal. They cannot certify that
a document has been sanitized. Page comparisons render at up to 72 dpi with
a 900-pixel longest edge. The largest mean RGB channel difference above 0.1%
requires review. At 2% (8% for image reconstruction) the check fails. These
heuristics can miss small details. Inspect outputs before relying on them.

To extend coverage, add a case and prerequisites in `real_pdf/scenarios.py`,
implement the adapter actions, add a saved-output check in `real_pdf/validators`
and cover both success and failure. The runner uses only the existing stack.
Run the normal test suite for scheduling, reporting, privacy and UI checks.
The optional E2E test requires `MANIPDF_TEST_PDF` pointing to an explicitly chosen
small, unlocked real document. It retains the resulting files under
`benchmark-results/acceptance`. Do not configure personal files in CI.

See the [engineering archive](../docs/HISTORY.md) for the original Windows engine comparison and raw samples.
