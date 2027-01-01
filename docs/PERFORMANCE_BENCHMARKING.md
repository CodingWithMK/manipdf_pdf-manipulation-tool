# Performance benchmarking for ManiPDF

Use this guide to measure how a change affects a real user task. Start with one workload, check its output, then compare the same workload before and after the change.

**Current workflow** · Use the [real PDF quick start](../benchmarks/QUICKSTART.md) for supported commands and [benchmark reference](../benchmarks/README.md) for validation. The examples below are design exercises from `c0855ae`. They assume separate experimental fixtures and optional pytest plugins. Keep those experiments isolated from the production runner.

| If you want to… | Start here |
| --- | --- |
| Time your first operation in a checkout | [Build the first benchmark](#1-build-the-first-benchmark) |
| Measure when a desktop user can see previews | [Measure the desktop workflow](#2-measure-the-desktop-workflow) |
| Plan tests for a new feature | [Write a benchmark contract](#3-write-a-benchmark-contract) |
| Add realistic PDFs or check resource use | [Workloads](#4-choose-representative-workloads) · [Measurement methods](#5-choose-the-measurement-method) |
| Compare branches or investigate a slowdown | [Compare revisions](#6-compare-revisions) |
| Make results repeatable for a team | [Repository integration](#7-integrate-the-suite) · [CI and reporting](#8-automate-and-review-results) |
| Understand the original 200-page experiment | [Historical reference](#9-understand-the-earlier-200-page-results) |

## 1. Build the first benchmark

**Question:** How long does the PDF engine take to render the first 12 previews of a 200-page text document?

The existing [preview_window function](../src/manipdf/core/utils.py) accepts a path, a zero-based start index and a window size. It returns the total page count and a list of PNG byte strings. This benchmark includes opening the file, rendering and PNG encoding. It excludes fixture creation, Qt widgets and process startup.

### Step 1. Prepare the environment

Run from the repository root with Python 3.12 and [uv](https://docs.astral.sh/uv/). Use the existing [project configuration](../pyproject.toml) and [lockfile](../uv.lock).

```sh
uv sync --locked
uv run --locked python -c "from pathlib import Path; Path('build/benchmarks').mkdir(parents=True, exist_ok=True)"
```

For a trial, the run commands below request the plugins through `uv run --with`. This keeps the trial out of the project manifest. For ongoing work, lock a dedicated group as described in [section 7](#7-integrate-the-suite).

Create the following two files. Keep them outside [tests/](../tests) so a normal functional run can stay fast. Run functional tests explicitly with `uv run pytest tests/` until test discovery is configured in section 7.

### Step 2. Generate one reusable fixture

**File · `benchmarks/conftest.py`**

```python
from pathlib import Path

from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas
import pytest


@pytest.fixture(scope="session")
def text_200(tmp_path_factory: pytest.TempPathFactory) -> Path:
    path = tmp_path_factory.mktemp("pdf-bench") / "text-200-v1.pdf"
    doc = Canvas(str(path), pagesize=(595, 842))
    for number in range(1, 201):
        doc.drawString(60, 762, f"Page {number} of 200")
        doc.drawString(60, 722, "ManiPDF performance sample. " * 3)
        doc.showPage()
    doc.save()
    with PdfReader(path) as check:
        assert len(check.pages) == 200
        assert "Page 200 of 200" in check.pages[-1].extract_text()
    return path
```

The fixture creates the content once per pytest session. Use the generated input read-only. Give each write operation a fresh destination. Fixed page content and layout make the workload reproducible, although PDF identifiers can vary between generations. For paired measurements across revisions, generate one file and reuse its exact bytes.

### Step 3. Time rendering and validate the result

**File · `benchmarks/core/test_preview.py`**

```python
from io import BytesIO
from pathlib import Path

import pytest
from PIL import Image
from pytest_benchmark.fixture import BenchmarkFixture

from manipdf.core.utils import preview_window


@pytest.mark.parametrize("start", [0, 100, 188])
def test_preview_window(
    benchmark: BenchmarkFixture, text_200: Path, start: int
) -> None:
    benchmark.extra_info.update(profile="text-200-v1", start=start, size=12)
    total, frames = benchmark.pedantic(
        preview_window,
        args=(text_200, start, 12),
        warmup_rounds=2,
        rounds=10,
        iterations=1,
    )

    assert total == 200
    assert len(frames) == 12
    for frame in frames:
        with Image.open(BytesIO(frame)) as image:
            assert image.format == "PNG"
            assert 0 < image.width <= 150
            assert 0 < image.height <= 200
            image.load()
```

The last window begins at index 188 and ends at index 199. One iteration per round makes each sample a single request. The assertions validate the returned batch outside the measured function. Keep page identity and selection correctness covered in [functional tests](../tests/unit/test_preview.py) as well. A fast empty result must fail.

### Step 4. Run and inspect

```sh
uv run --locked --with pytest-benchmark==5.3.1 pytest benchmarks/core/test_preview.py --benchmark-only --benchmark-json=build/benchmarks/core.json
```

**Expected result** · Three cases pass. The table shows the first, middle and final window separately. Read the units above the timing columns. Use the median as a first summary, inspect the spread and keep the JSON for later comparisons. The output file is a local artifact. Choose a fresh filename for any run you want to preserve.

If the first request matters to your feature, add a separate fresh-process measurement. Warm-up intentionally reduces the effect of imports, font initialization and caches.

## 2. Measure the desktop workflow

**Question:** Once the Extract tab is open, how long after a user selects a document does it take to populate the first preview strip?

The desktop adds scheduling, image decoding and layout work. The [Extract implementation](../src/manipdf/gui/main.py#L864) chooses the preview count from the viewport. The exact count can differ from the 12 pages used in section 1.

```mermaid
sequenceDiagram
    participant B as Benchmark
    participant T as Extract tab
    participant W as PDF worker
    participant Q as Qt event loop
    B->>T: Start timer and select PDF
    T->>W: Submit a bounded page window
    W-->>Q: Deliver count and PNG images
    Q->>T: Populate the preview widgets
    T-->>B: Matching document ready and worker idle
    B->>B: Stop timer and verify content
```

### Step 1. Add a GUI timing probe

**File · `benchmarks/gui/test_extract_latency.py`**

```python
from pathlib import Path
from time import perf_counter_ns

from pytestqt.qtbot import QtBot

from manipdf.gui.main import BasePanel, SelectiveExtractTab


def test_extract_ready(qtbot: QtBot, text_200: Path) -> None:
    panel = BasePanel("Organization", "Benchmark")
    tab = SelectiveExtractTab(panel)
    qtbot.addWidget(panel)
    qtbot.addWidget(tab)
    tab.resize(1100, 800)
    tab.show()
    qtbot.waitUntil(lambda: tab.isVisible(), timeout=5_000)

    start = perf_counter_ns()
    tab.load_pdf([text_200])
    qtbot.waitUntil(
        lambda: (
            tab.file_path == text_200
            and not tab._is_busy
            and tab.viewer_layout.count() > 0
        ),
        timeout=15_000,
    )
    elapsed_ms = (perf_counter_ns() - start) / 1_000_000

    assert tab._page_count == 200
    assert tab._window[0] == 0
    assert 0 < tab.viewer_layout.count() < 20
    print(f"extract.ready_ms={elapsed_ms:.2f}")
```

### Step 2. Run offscreen

Set the Qt platform **before** creating the application. In PowerShell run `$env:QT_QPA_PLATFORM = "offscreen"`. In Bash or Zsh run `export QT_QPA_PLATFORM=offscreen`.

```sh
uv run --locked --with pytest-qt==4.5.0 pytest -q -s benchmarks/gui/test_extract_latency.py
```

This is a single diagnostic sample. It uses pytest-qt and prints a timing. It is not a pytest-benchmark fixture, so `--benchmark-only` would exclude it. Repeat in fresh processes for comparisons. The 15-second timeout protects against a stalled test. It is not a performance target.

### Step 3. Harden the measurement as the feature evolves

- **Define readiness.** The probe stops when the first strip is populated. Polling adds observation delay. It does not prove pixels have reached a monitor. For finer timing, expose a completion signal carrying the document generation and rendered range. Attach the observer before starting the request.
- **Include the actual interaction.** For scrolling, set the scrollbar value and wait for the requested page to be visible. Do not call a private refresh method directly when measuring user latency. The current scroll path includes an intentional 80 ms debounce.
- **Reject stale work.** Select A, immediately select B, and verify that the measured completion belongs to B. Exercise both success and failure of A. See the [existing workflow test](../tests/e2e/test_gui_workflows_e2e.py#L207).
- **Measure responsiveness independently.** Schedule a Qt timer every 16 ms and record actual intervals with a monotonic clock. Report the longest interval and the distribution of excess delay over 16 ms. Collect enough ticks for tail statistics, including an idle control. A timer measures event-loop scheduling, not display frame rate.
- **Keep native behavior visible.** Repeat important journeys on a physical desktop at documented DPI and window size. Offscreen runs support repeatable automation. They cannot certify native dialog, compositor, keyboard or monitor behavior.

## 3. Write a benchmark contract

Before adding a new feature, define one user-visible outcome and one failure mode that could make a fast result misleading. Agree on those before optimizing the implementation.

```mermaid
flowchart TD
    Task["New feature or change"] --> Outcome["Define correct output and a user action"]
    Outcome --> Boundary{"What could become slow?"}
    Boundary -->|"Engine work"| Core["Time one validated operation"]
    Boundary -->|"Interaction"| GUI["Measure readiness and event-loop delay"]
    Boundary -->|"Startup or isolation"| Proc["Start a fresh process"]
    Boundary -->|"Long-running work"| Mem["Sample memory, handles and children"]
    Core --> Check["Verify the result outside the timer"]
    GUI --> Check
    Proc --> Check
    Mem --> Check
    Check --> Compare["Compare equivalent workloads and inspect variation"]
```

### Copy this contract into a feature proposal or pull request

```markdown
### Performance contract

- Scenario ID and owner
- User action and expected result
- Fixture profile, version, size and seed
- Start event and completion event
- Included work and excluded setup
- Primary metric, units and direction of improvement
- Resource or responsiveness guardrail
- Output checks and invalid-result conditions
- Environment, run profile and repetition policy
- Reference implementation or first baseline
- Decision threshold and evidence required to change it
- Result artifact and follow-up action
```

### Example · A future page reordering feature

| Contract field | Proposed value |
| --- | --- |
| Scenario | `gui.reorder.move_first_to_last.v1` |
| User outcome | Move page 1 to the end of a 200-page file and preserve every page exactly once. |
| Primary measurement | Start when the drop is accepted. Stop when the visible list reflects the new order. |
| Separate measurement | Time saving the reordered document through successful close. Reopen and verify the file after timing. |
| Correctness | Markers read 2 through 200, then 1. The source remains unchanged. Repeat with duplicate display names. |
| Resource guardrail | Record maximum live preview widgets and peak working set over repeated moves. |
| Comparison | Compare the first accepted implementation to later revisions using the same fixture and viewport. |
| Decision | Reject wrong page order immediately. Set a latency target after testing representative devices. |

If a feature has no predecessor, start with a correct reference implementation or a clearly labeled initial baseline. Avoid inventing a percentage improvement against an operation that did not exist.

### Select measurements by feature

| Change | Primary measure | Guardrail or content check |
| --- | --- | --- |
| Merge, split, extract | End-to-end time and pages per second | Distinct source markers, page order, destination collisions and handle release |
| Thumbnails, navigation, zoom | First useful preview and distant jump latency | Bounded widget count, correct page identity and worst event-loop stall |
| Search or text replacement | First match and total completion time | Expected matches, Unicode, unchanged unrelated content |
| OCR or future recognition engine | Seconds per page and peak process-tree memory | Known text recovered, language, resolution and failure behavior |
| Image conversion | Pages per second at a fixed DPI | Pixel dimensions, orientation and peak memory |
| Compression | Runtime and output/input byte ratio | Output reopens, page count and representative visual comparison |
| Batch processing | Completed documents per minute | Per-file status, memory growth, cancellation and partial-output cleanup |
| New background worker | Submission delay, queue wait and execution time | No stale UI updates, safe shutdown and exclusive native PDF ownership |
| CLI or plugin loading | Fresh-process help, version and representative command | Correct output streams, exit codes and optional dependencies absent |
| Branding or theme | Window construction and theme-switch latency | Peak working set, readable controls and both themes at different DPI settings |
| Packaging or installer | Installed bytes, first launch and upgrade duration | Both launchers, shared runtime, user files preserved and clean uninstall |

## 4. Choose representative workloads

A 200-page text document is a good starting point for preview navigation. A 50-page scan can require far more memory. Vary one property at a time before combining workloads.

| Profile ID | Proposed input | Question it answers |
| --- | --- | --- |
| `text-1-v1` | One page of text | How much fixed overhead is there? |
| `text-200-v1` | The fixture from section 1 | Is the existing preview path stable? |
| `text-1000-v1` | Same page recipe, 1,000 pages | Does initial work stay bounded as the document grows? |
| `mixed-200-v1` | Text, images, vector shapes, rotated and mixed-size pages | How do common layouts affect rendering and export? |
| `scan-50-v1` | Raster pages with known text, fixed DPI and language | What are recognition quality, latency and peak memory? |
| `images-100-v1` | Seeded images with a mix of unique and reused assets | Does decoding or image reuse dominate the workload? |
| `folders-v1` | Multiple directories with duplicate filenames and distinct page markers | Do bulk operations preserve file identity under load? |
| `stress-5000-v1` | Large generated file on a dedicated machine | Are limits, errors, cancellation and recovery predictable? |

**Fixture rules**

1. Record the generator version, random seed if used, page geometry, image resolution and expected markers. Increment the profile version if these change.
2. Generate files outside the timed section. Keep input bytes identical between candidates. Record a file fingerprint when sharing results.
3. Avoid accidentally benchmarking a single reused image when the goal is image decoding. Test repeated and distinct assets separately.
4. Store temporary documents under pytest's temporary directory or the ignored `build/benchmarks/` directory. Commit the generator and small metadata. Keep personal PDFs, public downloads and generated bulk data out of the repository.
5. Declare optional tools explicitly. If a local developer lacks Tesseract, record a skip with a reason. If a release claims OCR support, a missing engine is a failed release check.

## 5. Choose the measurement method

### 5.1 Engine operations

Use `pytest-benchmark` for synchronous functions with a clear start and finish. Each call must see equivalent inputs. A function that writes or mutates data needs round-specific setup.

- Use one iteration per round for operations that create files. Pass a setup function to `benchmark.pedantic` to create fresh destinations before each round.
- Keep fixture preparation, result inspection and cleanup outside timing unless they belong to the user action being measured.
- Check output page count and content. Rendering, editing and compression also need quality checks. A smaller file that lost images is a failed sample.
- Measure from a closed document when timing a public path-based function. Label a run that reuses an open document separately.

### 5.2 CLI and frozen applications

Use a parent process to launch a fresh child for every sample. The parent owns timing, timeout, output capture and validation. Use an absolute executable path, a temporary working directory and a controlled environment. For a frozen build, clear inherited `PYTHONPATH` and keep the entire bundle together.

| Scenario | Stop point | Required check |
| --- | --- | --- |
| CLI `--help` | Child exits | Exit 0 and expected command names |
| CLI `--version` | Child exits | Exact expected version |
| Extract 100 pages | Child exits after writing | Reopen the PDF and verify count, first and last markers |
| GUI cold process | First explicit ready event received by parent | Correct window, icon and selected panel |
| GUI `--smoke-test` | Child exits | Exit 0 within timeout |

The existing [bundle runner](../packaging/scripts/build_bundle.py) provides smoke checks. Its GUI measurement includes shutdown. Label that measurement **launch to exit**. A fresh process can still benefit from the operating system's file cache. State whether the run follows warm-up or a genuine cold machine start.

### 5.3 Memory and lifecycle

Use `psutil` to inspect process memory and children. PDFium and Qt allocate native memory, so Python allocation tracing alone misses part of the workload.

| Metric | How to collect it | Interpretation |
| --- | --- | --- |
| Baseline RSS | Sample after initialization settles | Memory resident before the action |
| Peak working set | Prefer an OS peak counter for isolated runs. Otherwise sample periodically and record the interval. | A sampled maximum can miss short spikes. Process-lifetime peaks include startup. |
| Retained RSS | Sample after closing the document, draining events and waiting the same settling interval | A change after one run can reflect caching. |
| Growth over time | Repeat open, scroll, replace and close 50 times. Compare early and late settled samples. | Continued growth warrants investigation. A stable plateau may be expected. |
| Process-tree memory | Sample the parent and live children at the same instant during OCR and Office conversion | Summed RSS can double-count shared pages. Report the collection method. |
| Resource cleanup | Count handles or file descriptors, threads and child processes. Rename a completed input immediately. | A lingering file lock can matter more to users than a small memory increase. |

**Long-running test recipe**

1. Start a dedicated process, create the application and record the idle baseline.
2. Open one generated PDF, jump to the final page and replace it with another. Verify the second document is visible.
3. Close the document, allow deferred Qt cleanup and record the settled measurements.
4. Repeat without restarting the process. Include a failed operation and a cancellation when supported.
5. Save the full series. If memory keeps increasing, reproduce with fewer components and use a profiler to identify the owner.

Do not force garbage collection in the primary run. A separate diagnostic run may use it to distinguish delayed collection from retained references. Never label an end-minus-start RSS difference as peak memory.

### 5.4 Profiling after a regression

| Symptom | First investigation |
| --- | --- |
| Slower CLI help | Compare import time and optional engine initialization. |
| Slow first preview | Time document open, rasterization, PNG encoding, Qt decoding and widget layout separately. |
| Unresponsive window | Compare event-loop delays with job submission, GUI-thread file access and completion callbacks. |
| Increasing memory | Compare Python allocation snapshots with process RSS, native image counts, child lifetimes and file handles. |
| Larger distribution | Diff file inventories by path and size. Check Qt modules, duplicated libraries, artwork and vendor files. |

Profile after measuring the uninstrumented case. Profilers can change the timing. Preserve the workload and confirm any fix by rerunning the original benchmark.

## 6. Compare revisions

### 6.1 Use matched conditions

```mermaid
flowchart LR
    Fixture["Generate one fixture"] --> A["Baseline checkout"]
    Fixture --> B["Candidate checkout"]
    A --> Run["Alternate execution order"]
    B --> Run
    Run --> Verify{"Outputs valid?"}
    Verify -->|"No"| Fail["Report correctness failure"]
    Verify -->|"Yes"| Stats["Summarize paired samples"]
    Stats --> Review["Inspect variation and decide"]
```

1. Choose the reference commit and candidate. Record both revisions and whether either checkout contains local changes. Use separate worktrees or isolated source directories so builds cannot overwrite each other.
2. Match operating system, CPU, architecture, power mode, Python, dependency versions, Qt platform, viewport, DPI and vendor selection. If dependency changes are the subject of the test, identify those differences.
3. Generate and validate one input. Use the same harness version. Confirm each process imports its intended checkout or runs its intended executable.
4. For an initial process comparison, warm each candidate once. Collect at least seven measured pairs, alternating A then B and B then A. Run one candidate at a time. For the section 1 microbenchmark use its stated two warm-ups and ten measured rounds.
5. Keep all raw samples, including slow ones. Record crashes, timeouts and invalid outputs separately. Investigate anomalous samples before excluding any and document the reason.
6. Report median, range, sample count and paired differences. Seven samples are useful for an initial comparison. They cannot reliably estimate a 99th percentile. Increase repetitions for noisy or close decisions.

For latency and memory, calculate the percentage change as `100 × (candidate − baseline) / baseline`. A positive value means an increase. For throughput, higher is generally better. When the baseline is zero, report an absolute difference.

### 6.2 Store and compare pytest-benchmark runs

Run these from the same checkout when comparing a local change to a saved run. For separate worktrees point both runs to the same **absolute** benchmark storage directory and verify the baseline ID.

```sh
uv run --locked --with pytest-benchmark==5.3.1 pytest benchmarks/core --benchmark-only --benchmark-storage=file://build/benchmarks/history --benchmark-save=reference
uv run --locked --with pytest-benchmark==5.3.1 pytest benchmarks/core --benchmark-only --benchmark-storage=file://build/benchmarks/history --benchmark-compare=0001 --benchmark-json=build/benchmarks/candidate.json
```

Replace `0001` with the saved run ID printed by the first command. This is a convenient sequential comparison. Use alternating paired runs from section 6.1 before attributing small differences to a change. Do not treat an old laptop baseline as a pass/fail threshold for a hosted runner.

### 6.3 Start with an explicit review policy

| Condition | Proposed response |
| --- | --- |
| Wrong document, missing output, unbounded previews or a confirmed leak | Fail the affected check regardless of timing. |
| Timing change within the measured noise range | Record it and make no speed claim. |
| Repeatable slowdown beyond typical variation | Reproduce on the same machine, inspect the absolute user impact and profile the affected stage. |
| Large increase consistent across machines or a violated agreed budget | Require a fix or a documented trade-off before release. |
| Approved change to algorithm, fixture or capability | Retain the old history, explain the change and establish a versioned baseline. |

If the team needs an initial triage rule, flag a 10% slowdown for review and repeat a 20% slowdown on a controlled runner. These are proposed alerts. Calibrate each scenario from repeated unchanged builds before making it a release gate.

## 7. Integrate the suite

### 7.1 Add the permanent development group

Once the trial is useful, add the plugins to a dedicated dependency group. The application and PyInstaller runtime do not need benchmark packages.

```sh
uv add --group benchmark pytest pytest-benchmark pytest-qt psutil
uv sync --locked --group benchmark
```

Review and commit the resulting `pyproject.toml` and `uv.lock` changes with the benchmark infrastructure. In `pyproject.toml`, merge the following settings with any existing pytest configuration.

```toml
[tool.pytest.ini_options]
testpaths = ["tests"]
addopts = "--import-mode=importlib"
```

The search path keeps default pytest runs focused on functional tests. Importlib mode allows repeated test module names across directories. It changes import behavior, so rerun the full functional suite and resolve any helper imports before adopting it. Unique module filenames are a simpler alternative if import mode must stay unchanged.

```sh
uv run --locked pytest -q
uv run --locked --group benchmark pytest benchmarks/core --benchmark-only
uv run --locked --group benchmark pytest benchmarks/gui -s
```

The GUI command assumes a working display or the offscreen setting from section 2. Apply `--benchmark-only` only to tests using the benchmark fixture. Keep custom process and GUI checks in their own invocation.

### 7.2 Grow by responsibility

```text
benchmarks/
  README.md              Commands, profiles and ownership
  conftest.py            Shared fixture registration
  fixtures/              PDF and image recipes as they grow
  core/                  Engine operations
  gui/                   Preview, navigation and event-loop latency
  cli/                   Command startup and command workflows
  memory/                Resource lifetime and stress cycles
  distribution/          Frozen programs, build time and size
  infrastructure/        Reusable process runner and reporting
build/benchmarks/        Ignored fixtures, JSON and local reports
```

Start with the two tests and fixture from sections 1 and 2. Add a shared helper once a second scenario needs it. Keep benchmark-only dependencies out of `src/manipdf`. Use unique test names and stable scenario IDs. Commit only intentional baseline summaries or recipes. Store raw results as CI artifacts.

### 7.3 Implementation milestones

| Order | Smallest useful change | Done when |
| --- | --- | --- |
| 1 | Add a fixture and the three preview positions. | A new checkout produces valid PNGs and a timing JSON file. |
| 2 | Add the GUI timing probe and distant scrolling. | The test waits for the correct document and reports the observed window size. |
| 3 | Add isolated CLI and frozen-process runs. | Each sample records exit code, elapsed time, version and output validation. |
| 4 | Add peak memory and repeated-use tracking. | Reports distinguish startup, peak, retained memory and child processes. |
| 5 | Add matched baseline comparisons. | The same fixture and runner can reproduce a result from recorded revisions. |
| 6 | Automate reports and introduce calibrated gates. | A pull request shows useful evidence without failing on ordinary runner variation. |

## 8. Automate and review results

### 8.1 Choose a run profile

Keep functional checks in the [existing Windows workflow](../.github/workflows/ci.yml). Introduce a separate `.github/workflows/benchmarks.yml` when the first suite is stable. The following profile names are a proposed convention. They are not installed command-line flags.

| Profile | Trigger | Scope | Result |
| --- | --- | --- | --- |
| Quick | Local change or pull request | Changed feature, representative small input and one larger input | Correctness plus timing summary |
| Standard | Main branch or manual comparison | Core, CLI and desktop workflows with matched reference | Paired results and warnings |
| Full | Scheduled | Multiple document profiles, optional engines and repeated navigation | Trend report and resource history |
| Stress | Manual on a dedicated runner | Large files, repeated open and close cycles, cancellation and recovery | Peak resource use and failure evidence |
| Release | Candidate build | Actual packaged programs on every advertised platform | Artifact sizes, launcher behavior and capability checks |

**Suggested workflow sequence**

1. Check out the reference and candidate separately. Pin the environment and record the runner configuration.
2. Install the locked benchmark group. Create one fixture set and record its fingerprint.
3. Run ordinary correctness checks. Stop if the workload is invalid.
4. Run matching scenarios sequentially. Disable parallel test distribution during timing and avoid running builds concurrently.
5. Upload raw results, a sanitized environment record and a Markdown job summary. Retain failed-case diagnostics without including document contents or personal paths.
6. Start with advisory timing reports on shared runners. Require controlled confirmation before blocking a release on timing alone.

### 8.2 Preserve the evidence

Use one directory per revision, machine and run. Keep baseline and candidate samples separate. Do not overwrite the reference automatically when a pull request passes.

```text
build/benchmarks/<revision>/<platform>/<run-id>/
  environment.json     CPU, RAM, OS, Python, Qt, engine versions and power mode
  fixtures.json        Profile IDs, seeds, input sizes and fingerprints
  core.json            Raw pytest-benchmark output
  processes.json       CLI, GUI and frozen child-process measurements
  memory.json          Time series, sampling interval and included processes
  report.md            Summary, decision, limitations and next investigation
```

Only `core.json` is produced directly by the first example. Add the other artifacts as their collectors are implemented. The GUI probe initially prints a single value. Capture it in a structured runner before tracking it as a trend.

### 8.3 Review a feature change

Use this table in the pull request. Include units in each metric name. Link to the raw data and record the reason for any change in fixture or measurement boundary.

| Scenario and profile | Reference median | Candidate median | Spread and pairs | Output check | Decision |
| --- | ---: | ---: | --- | --- | --- |
| First preview, ms | — | — | — | Valid page markers | — |
| Peak working set, MiB | — | — | — | Same document and viewport | — |
| Feature-specific outcome | — | — | — | State the requirement | — |

**Ready for review**

- [ ] The scenario describes a user action and a measurable completion event.
- [ ] Input, output and failure behavior are verified independently of speed.
- [ ] The run distinguishes process startup, warm operation and long-session behavior where relevant.
- [ ] The comparison records versions, sample counts, variation and limitations.
- [ ] An absent dependency, timeout or crash cannot produce a misleadingly fast result.
- [ ] The team knows which result would cause a fix, a rerun or an accepted trade-off.
- [ ] A new feature without an earlier implementation has a named first baseline.

## 9. Understand the earlier 200-page results

The earlier work answered two different questions. Preserve the distinction when adding new measurements.

### Experiment A · How much work must finish before the first preview?

The original benchmark generated a 200-page text PDF and compared preparing every page with preparing the first 12 display-sized previews. It measured thumbnail generation and widget construction in separate Windows processes. The additional peak working set was measured relative to each process's starting high-water mark.

| Work performed | Preparation time | Additional peak working set |
| --- | ---: | ---: |
| All 200 pages | 7,751 ms | 31.98 MiB |
| First 12 previews | 117 ms | 5.37 MiB |

This demonstrates the benefit of reducing initial work. It does not measure how long it takes to visit all 200 pages or how a scan-heavy workload behaves.

### Experiment B · Did the Phase 3 blueprint changes affect an already bounded viewer?

Both revisions already loaded previews in windows. The comparison used the earlier commit `9872c06` and the working implementation subsequently committed through `c0855ae`. It used seven measured runs after warm-up, alternating order, on Windows with Qt offscreen. The observed viewport requested 13 previews. The builds omitted vendor payloads.

| Median | Earlier | Later |
| --- | ---: | ---: |
| Frozen CLI help | 701 ms | 670 ms |
| Frozen extraction of 100 pages | 622 ms | 584 ms |
| First 13 previews | 87.9 ms | 87.1 ms |
| Scroll to the last page | 137.6 ms | 134.0 ms |
| Frozen GUI peak working set | 76.16 MiB | 81.12 MiB |

The timing ranges overlapped. The repeatable finding was the increase in GUI memory. A separate logo-only comparison measured roughly 4.9 MiB more peak memory with the larger artwork. This illustrates why a controlled follow-up is useful before attributing a change to a particular implementation.

The historical local scripts were `build/bench.py`, `build/perf-phase3/compare.py` and `build/perf-phase3/logo_control.py`. Their results were written under `build/perf-phase3/`. These are ignored local artifacts and may be absent in another checkout. The examples in this guide are independent of those files. They use different measurement boundaries, so treat their first accepted results as new baselines.

## Troubleshooting

| Symptom | Check first |
| --- | --- |
| Unknown benchmark argument or missing fixture | Run the command with the matching trial plugin or the locked benchmark group. |
| No GUI results in the benchmark table | Run the GUI probe separately with `-s`. It uses `qtbot` and prints its own measurement. |
| Qt cannot initialize a display | Set `QT_QPA_PLATFORM=offscreen` before starting pytest, or use a native desktop session. |
| Saved baseline cannot be found | Check the storage directory, displayed machine ID, run number and test IDs. |
| A reported speedup seems implausibly large | Inspect actual output, skipped operations, cache state and whether both samples finished the same work. |
| A later window is unexpectedly slow | Repeat with the same fixture, isolate background load and inspect individual samples before assuming page position is responsible. |
| Memory stays high after closing a file | Compare repeated settled samples, handles, temporary files and child processes before calling it a leak. |

**Recommended first contribution** · Land the text fixture and three core preview cases, then add the desktop readiness probe. Use those results to agree on the first comparison policy before expanding to OCR, memory stress or packaged release gates.
