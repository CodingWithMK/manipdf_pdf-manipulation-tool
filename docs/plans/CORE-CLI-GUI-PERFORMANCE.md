# ManiPDF performance on Windows

Baseline `9375b90` and the performance branch used the first 20 pages of the same 186-page PDF. The document, command arguments, screenshots and artifacts remain local.

## Findings

- **Core.** The largest cost was ReportLab encoding compressed image streams again as ASCII85. Direct binary Flate and JPEG reduced image import time by 66-70% across all layers and PDF size by 19.7%. The setting applies process-wide when ManiPDF first imports its Canvas module. Other ReportLab users sharing that interpreter will also write binary streams. No dependency changes.
- **CLI.** Each invocation pays for Python and module imports. Typer command construction took 13-15 ms at the candidate medians. Deferring the renderer, PDF reader and Canvas to relevant operations reduced peak CLI memory from 223.8 to 130.5 MiB for image import and 163.7 to 126.1 MiB for export. Some imports now count toward the operation itself. Keep standalone process semantics.
- **GUI.** Widgets already dispatch work through PdfWorker. On image import the worker occupied 12.294 s of the 12.297 s median click interval. Median maximum event gaps fell from 343 to 32 ms. Changing the adapter or adding threads would leave the dominant work intact. Offscreen timings do not measure native display or packaged startup.
- **PNG export.** Pillow already copies BGR into RGB for the default PDFium bitmap. Removing a second copy saves memory. At 300 dpi PNG level 3 increased total bytes by 4.6%. Encoding the same decoded pages in alternating order reduced median CPU from 7.75 to 6.72 s (three trials after warmup). Core wall time was essentially flat. CLI and GUI median times improved.
- **Regressions and uncertainty.** Compare medians rose 11.5% in Core and 7.4% in CLI while GUI fell 6.8%. In a second alternating test with fresh processes the Core medians were 6.295 and 6.497 s. Holding imports constant and switching only the bitmap copy gave 6.152 and 6.289 s. The ranges overlap. Rendering both documents remains expensive. Resolution, RGB threshold and stencil logic are unchanged. Core numbering rose 0.142 s and embedded extraction rose 0.138 s. GUI blank window time rose 0.085 s while click time fell. These small samples do not establish a stable cause.

## Correctness and coverage

Windows and Python 3.12.16. Each full run returned 52 passes, 52 visual checkpoints, 10 skips, no failures and no blocked cases. OCR lacked Tesseract or language data. Office conversion needs an Office input. CLI has no preview and GUI lacks the zero-degree rotation chain. The original digest was unchanged.

All 52 checkpoints matched their baseline outputs automatically. PDF checks used strict pypdf reopening and PDFium text, size, rotation and rendered pixel comparisons at 0.75 scale. Image checks used decoded pixels. Repeated conversion trials also matched PNG DPI. This checks for changes from baseline, without establishing that every visual detail was correct in the original output. Redaction validation included target removal and black masks. Ruff and mypy passed. Pytest returned 155 passes and one opt-in skip.

## Repeating the comparison

On each revision, use the same Python environment and a separate output directory. Run the following in PowerShell for each layer. Replace the input placeholder with the same local document. Omit the cases filter and use quick mode for full coverage. The standard runner includes prerequisites and validates each case. For tighter comparisons, reuse identical PNG and watermark inputs and alternate revisions per round as above. The extra timers were local probes outside production code.

```powershell
foreach ($suite in 'core','cli','gui') {
    .venv/Scripts/python benchmarks/run.py --input '<local.pdf>' --pages ((1..20) -join ',') --suite $suite --mode benchmark --repeat 3 --timeout 600 --cases to-pdf,compare,blank,preview,number,watermark,edit-text,redact,images
}
```

## Repeated measurements

Times are seconds. Each cell shows the median and range of three measured runs after an excluded warmup. Versions ran serially in baseline-first, candidate-first, baseline-first order. The layer order reversed between rounds. Distinct processes loaded each version from separate source snapshots. The CLI launched a fresh interpreter per command. The offscreen GUI reused Qt within a round and built a window per case. Validation ran outside the timer.

The timed image import reads the same 20 baseline PNGs in numerical order. Compare uses the same watermarked second document. Blank creates one empty page as a startup control. The full workflow below also tests the new PNGs as input.

| Layer | Operation | Before (s) | After (s) | Time change | Bytes before | Bytes after |
| --- | --- | --- | --- | --- | --- | --- |
| core | to-pdf | 38.277 (34.166–45.105) | 11.579 (11.086–16.880) | -69.7% | 38218925 | 30705789 |
| core | from-pdf | 12.981 (12.346–22.489) | 13.111 (11.945–13.488) | +1.0% | 20445092 | 21386122 |
| core | compare | 6.384 (6.359–9.038) | 7.116 (7.113–8.626) | +11.5% | 2502314 | 2502314 |
| core | blank | 0.004 (0.003–0.040) | 0.005 (0.004–0.018) | +29.0% | 445 | 445 |
| cli | to-pdf | 37.570 (35.947–43.329) | 12.780 (12.411–15.764) | -66.0% | 38218925 | 30705789 |
| cli | from-pdf | 14.638 (13.766–14.830) | 12.900 (12.394–16.848) | -11.9% | 20445092 | 21386122 |
| cli | compare | 7.501 (7.195–7.947) | 8.057 (7.127–9.345) | +7.4% | 2502314 | 2502314 |
| cli | blank | 1.597 (1.236–2.637) | 1.225 (1.079–1.439) | -23.3% | 445 | 445 |
| gui | to-pdf | 36.773 (36.641–48.227) | 12.503 (11.716–12.875) | -66.0% | 38218925 | 30705789 |
| gui | from-pdf | 13.133 (12.417–18.934) | 11.774 (10.984–13.895) | -10.3% | 20445092 | 21386122 |
| gui | compare | 6.947 (6.161–7.826) | 6.473 (6.170–7.466) | -6.8% | 2502314 | 2502314 |
| gui | blank | 0.414 (0.398–1.187) | 0.499 (0.386–0.600) | +20.6% | 445 | 445 |
| core | preview | 0.256 (0.231–0.277) | 0.257 (0.194–0.298) | +0.6% | 121839 | 121839 |
| core | watermark | 0.876 (0.772–1.253) | 0.823 (0.743–0.863) | -6.0% | 2370936 | 2370936 |
| core | number | 0.777 (0.772–0.809) | 0.919 (0.776–1.144) | +18.2% | 2348166 | 2348166 |
| core | edit-text | 0.875 (0.842–0.903) | 0.839 (0.758–0.880) | -4.1% | 2256798 | 2256798 |
| core | redact | 1.686 (1.626–1.780) | 1.614 (1.521–1.649) | -4.2% | 3125079 | 3124589 |
| core | images | 1.682 (1.488–1.692) | 1.820 (1.634–1.828) | +8.2% | 3215342 | 3215342 |
| cli | watermark | 2.149 (2.132–2.219) | 2.030 (2.001–2.140) | -5.5% | 2370936 | 2370936 |
| cli | number | 2.201 (2.033–2.204) | 2.149 (1.757–2.168) | -2.3% | 2348166 | 2348166 |
| cli | edit-text | 2.154 (2.140–2.569) | 2.131 (1.964–2.401) | -1.0% | 2256798 | 2256798 |
| cli | redact | 2.895 (2.806–2.921) | 2.961 (2.838–3.065) | +2.3% | 3125079 | 3124589 |
| cli | images | 2.902 (2.864–2.967) | 2.626 (2.589–3.083) | -9.5% | 3215342 | 3215342 |
| gui | preview | 0.506 (0.488–0.672) | 0.533 (0.481–0.581) | +5.3% | 0 | 0 |
| gui | watermark | 1.280 (1.248–2.148) | 1.138 (0.988–1.302) | -11.1% | 2370936 | 2370936 |
| gui | number | 1.115 (1.089–1.120) | 0.981 (0.954–1.097) | -12.0% | 2348166 | 2348166 |
| gui | edit-text | 1.037 (1.016–1.188) | 0.985 (0.847–1.207) | -5.0% | 2256798 | 2256798 |
| gui | redact | 1.861 (1.780–1.928) | 1.950 (1.573–1.998) | +4.8% | 3125079 | 3124589 |
| gui | images | 1.785 (1.622–1.839) | 1.867 (1.784–2.118) | +4.6% | 3215342 | 3215342 |

GUI preview produces a screenshot only. File sizes exclude screenshots. The last 17 rows used a separate series with the same round order and no extra timing probes.

## CLI timing breakdown

Median seconds. CLI imports cover the entry point and command module. Dispatch covers Typer command construction. Parsing includes callback entry and path handling up to the Core import. The operation includes imports deferred inside the function. The remainder includes process startup, the benchmark pipe, metrics collection and exit. Medians need not add up.

| Case | Version | CLI imports | Dispatch | Parsing | Core module | Operation | Outside launch | Peak MiB |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| blank | before | 0.492 | 0.015 | 0.005 | 0.519 | 0.004 | 0.297 | 44.6 |
| blank | after | 0.558 | 0.015 | 0.007 | 0.365 | 0.006 | 0.255 | 36.9 |
| from-pdf | before | 0.440 | 0.012 | 0.004 | 0.632 | 13.196 | 0.239 | 163.7 |
| from-pdf | after | 0.465 | 0.015 | 0.004 | 0.050 | 12.164 | 0.212 | 126.1 |
| to-pdf | before | 0.422 | 0.011 | 0.010 | 0.594 | 36.239 | 0.257 | 223.8 |
| to-pdf | after | 0.535 | 0.015 | 0.006 | 0.053 | 11.896 | 0.250 | 130.5 |
| compare | before | 0.440 | 0.011 | 0.005 | 0.470 | 6.262 | 0.276 | 124.2 |
| compare | after | 0.428 | 0.013 | 0.004 | 0.300 | 6.996 | 0.294 | 124.5 |

## GUI timing breakdown

Median seconds except for event gaps. Click includes dispatch, the worker and completion. Other includes window creation, input preparation, widget checks and cleanup. The event gap measures polling delay and includes system scheduling.

| Case | Version | Click to completion | Worker | Screenshot | Other | Median max gap (ms) |
| --- | --- | --- | --- | --- | --- | --- |
| blank | before | 0.078 | 0.005 | 0.079 | 0.304 | 62.0 |
| blank | after | 0.046 | 0.006 | 0.094 | 0.374 | 31.0 |
| from-pdf | before | 12.922 | 12.677 | 0.063 | 0.152 | 250.0 |
| from-pdf | after | 11.453 | 11.429 | 0.078 | 0.223 | 31.0 |
| to-pdf | before | 36.562 | 36.546 | 0.063 | 0.148 | 343.0 |
| to-pdf | after | 12.297 | 12.294 | 0.078 | 0.128 | 32.0 |
| compare | before | 6.750 | 6.748 | 0.078 | 0.123 | 47.0 |
| compare | after | 6.266 | 6.253 | 0.063 | 0.169 | 47.0 |

## Full workflow checks

Each cell shows one before → after timing in seconds. These smoke runs include variable system load and are for coverage only. The measured rounds above are the basis for performance conclusions. Review means automated checks passed with a visual checkpoint.

| Case | Core | CLI | GUI | After status (Core / CLI / GUI) |
| --- | --- | --- | --- | --- |
| preview | 0.732 → 0.510 | — | 2.107 → 1.674 | PASS / SKIPPED / PASS |
| split | 1.090 → 2.818 | 5.455 → 5.773 | 3.486 → 4.428 | PASS / PASS / PASS |
| extract | 0.096 → 0.061 | 1.414 → 1.320 | 0.869 → 0.788 | PASS / PASS / PASS |
| separate | 0.167 → 0.263 | 1.789 → 1.489 | 1.080 → 1.369 | PASS / PASS / PASS |
| rotate | 0.094 → 0.171 | 1.618 → 2.436 | 1.488 → 1.308 | PASS / PASS / PASS |
| nup | 1.369 → 2.921 | 2.757 → 2.993 | 3.786 → 2.810 | REVIEW / REVIEW / REVIEW |
| encrypt | 1.564 → 2.149 | 3.597 → 4.247 | 2.637 → 1.937 | PASS / PASS / PASS |
| watermark | 1.112 → 1.591 | 3.088 → 2.368 | 2.331 → 1.882 | REVIEW / REVIEW / REVIEW |
| number | 0.846 → 1.699 | 2.390 → 2.458 | 2.741 → 1.633 | REVIEW / REVIEW / REVIEW |
| compress | 0.660 → 1.559 | 3.421 → 2.389 | 2.067 → 1.374 | PASS / PASS / PASS |
| from-pdf | 10.789 → 15.330 | 16.075 → 13.623 | 20.035 → 14.505 | REVIEW / REVIEW / REVIEW |
| no-match | 0.765 → 1.139 | 1.942 → 2.461 | 1.850 → 1.161 | PASS / PASS / PASS |
| sort | 0.112 → 0.204 | 1.367 → 1.788 | 0.427 → 0.512 | PASS / PASS / PASS |
| delete | 0.732 → 1.591 | 2.288 → 2.123 | 1.496 → 1.979 | PASS / PASS / PASS |
| redact | 1.504 → 3.688 | 4.525 → 3.380 | 2.887 → 4.939 | REVIEW / REVIEW / REVIEW |
| edit-text | 0.915 → 1.796 | 4.710 → 2.457 | 1.561 → 1.745 | REVIEW / REVIEW / REVIEW |
| images | 1.688 → 3.077 | 3.803 → 3.023 | 3.861 → 3.600 | REVIEW / REVIEW / REVIEW |
| ocr | — | — | — | SKIPPED / SKIPPED / SKIPPED |
| office | — | — | — | SKIPPED / SKIPPED / SKIPPED |
| blank | 0.003 → 0.004 | 2.105 → 1.380 | 0.435 → 0.264 | PASS / PASS / PASS |
| merge | 0.263 → 0.507 | 2.302 → 1.848 | 0.886 → 0.987 | PASS / PASS / PASS |
| wrong-password | 0.033 → 0.040 | 3.450 → 1.679 | 0.443 → 0.242 | PASS / PASS / PASS |
| decrypt | 1.122 → 1.939 | 5.225 → 4.425 | 2.504 → 1.273 | PASS / PASS / PASS |
| to-pdf | 37.601 → 20.185 | 61.508 → 20.094 | 54.306 → 11.756 | REVIEW / REVIEW / REVIEW |
| compare | 6.876 → 7.462 | 10.557 → 12.744 | 8.301 → 9.621 | REVIEW / REVIEW / REVIEW |
| overlay | 0.898 → 1.342 | 4.758 → 2.213 | 3.101 → 3.394 | REVIEW / REVIEW / REVIEW |
| rotation-0 | 0.088 → 0.109 | 2.127 → 1.122 | — | PASS / PASS / SKIPPED |
| rotation-0-edit | 1.473 → 1.232 | 6.125 → 2.316 | — | REVIEW / REVIEW / SKIPPED |
| rotation-0-redact | 1.883 → 3.419 | 5.617 → 3.088 | — | REVIEW / REVIEW / SKIPPED |
| rotation-90 | 0.137 → 0.144 | 1.826 → 3.051 | 0.327 → 0.482 | PASS / PASS / PASS |
| rotation-90-edit | 0.915 → 1.772 | 3.977 → 3.689 | 1.341 → 1.326 | REVIEW / REVIEW / REVIEW |
| rotation-90-redact | 1.714 → 2.523 | 4.749 → 4.095 | 2.842 → 2.577 | REVIEW / REVIEW / REVIEW |
| rotation-180 | 0.096 → 0.136 | 1.810 → 1.327 | 0.313 → 0.312 | PASS / PASS / PASS |
| rotation-180-edit | 0.820 → 1.331 | 4.558 → 4.733 | 1.513 → 1.263 | REVIEW / REVIEW / REVIEW |
| rotation-180-redact | 1.966 → 2.874 | 4.712 → 6.178 | 3.385 → 2.340 | REVIEW / REVIEW / REVIEW |
| rotation-270 | 0.079 → 0.135 | 2.349 → 2.798 | 0.680 → 0.342 | PASS / PASS / PASS |
| rotation-270-edit | 1.520 → 1.336 | 3.580 → 3.887 | 2.897 → 1.183 | REVIEW / REVIEW / REVIEW |
| rotation-270-redact | 2.281 → 3.284 | 5.959 → 5.755 | 4.785 → 2.139 | REVIEW / REVIEW / REVIEW |
