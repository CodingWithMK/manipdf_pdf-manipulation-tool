# Comparing ManiPDF PDF engines on Windows

Use Python 3.12 and run from the repository root with fresh snapshot directories. Keep the old PyMuPDF runtime isolated in build/oldperf. Never include it in a release.

```powershell
uv sync --locked
uv run python packaging/scripts/build_bundle.py --clean
git archive -o build/oldperf.zip c0855ae src assets
git archive -o build/mitbase.zip 257a9c3 src assets
.venv/Scripts/python.exe -m zipfile -e build/oldperf.zip build/oldperf
.venv/Scripts/python.exe -m zipfile -e build/mitbase.zip build/mitbase
uv pip install --target build/oldperf/src --python .venv/Scripts/python.exe pymupdf==1.27.2.2
.venv/Scripts/python.exe benchmarks/compare.py
```

The runner reuses build/perf-phase3/sample.pdf or creates an equivalent fixture. Each run replaces build/comparison/samples.json. Save earlier runs separately. Array order is PyMuPDF, migration baseline, optimized working tree. Only the current build runs frozen scenarios. The runner validates outputs and requires assertions enabled.

One process per source version remains idle while another times an operation. Each scenario discards one warm-up, then measures seven samples per version in rotating order. Core times exclude imports, garbage collection and output checks. CPU time can be zero below the Windows timer resolution. Peak memory includes previous operations.

Desktop scenarios start fresh processes with Qt offscreen. Startup ends after first event processing. First preview includes deferred imports and the final jump includes debounce. Close other workloads and retain machine details, revisions and the input hash. Avoid hard timing thresholds on shared CI hosts.
