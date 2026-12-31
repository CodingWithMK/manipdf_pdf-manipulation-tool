# How ManiPDF works under the hood

**Start with a question.** If you ask for pages `3,1,3`, why does Extract return two pages while Sort returns three? Follow that question through the code and you will learn how most of ManiPDF works without opening the main window.

This guide follows commit `c0855ae`. Use the [repository review](../MANIPDF_REPOSITORY_REVIEW.md) as a reference. Each step points to a short section when it adds context. The review also contains proposed designs. Follow the source links here for the implementation that exists today.

| Time available | Path | What you should be able to explain |
| --- | --- | --- |
| 5 minutes | [Step 1](#1-see-the-result-first) | What the user asks for and what comes back |
| 20 minutes | Steps 1–3 | How a command becomes a saved PDF, including lists, sets and page indexes |
| 60 minutes | Steps 1–6 | How layout, previews, OCR, dependency discovery, packaging and tests fit together |
| Another 5 minutes | [Optional desktop bridge](#optional-desktop-bridge) | How the desktop calls the same functions in the background |

Times are reading estimates after setup. **Skip stylesheets, widget construction, generated build files and the contents of the lockfile on the first pass.** Open one function and its test side by side. Predict the result, run the test, then find the line that explains it.

## 1. See the result first

**5 minutes · Start with the tests.** From the repository root, install the locked environment and run these two cases. The tests create their own temporary PDFs.

```sh
uv sync --locked
uv run --locked pytest -q tests/unit/test_organization.py::test_extract_pages tests/unit/test_organization.py::test_sort_pages_allows_duplicates
```

Read [the three-page fixture](../tests/conftest.py#L22), then [the two tests and their assertions](../tests/unit/test_organization.py#L82-L103). Each page contains its own number. A test can therefore detect a wrong page even if the output count looks correct.

Now try the same selection through the CLI. Use an empty working folder for the outputs. If the names below already exist, choose fresh ones. These commands create a three-page document, print a number on each page and save two different selections.

```sh
uv run --locked manipdf blank --pages 3 -o study-blank.pdf
uv run --locked manipdf number study-blank.pdf -o study-input.pdf
uv run --locked manipdf extract study-input.pdf --pages "3,1,3" -o study-extract.pdf
uv run --locked manipdf sort study-input.pdf --order "3,1,3" -o study-sort.pdf
```

Open the two results. Look at the **numbers printed on the pages**, rather than the viewer's page counter.

| File | Printed page labels, in order |
| --- | --- |
| `study-extract.pdf` | Page 1 of 3 → Page 3 of 3 |
| `study-sort.pdf` | Page 3 of 3 → Page 1 of 3 → Page 3 of 3 |

The unit tests passed zero-based lists directly to the core. The CLI accepted a string with one-based numbers. **Where did the translation happen?** That is the next thing to find.

## 2. Follow one command through the layers

**5 minutes · Read only these five stops.** An *adapter* translates a user's request into Python arguments. The *core* handles PDF operations. The *engine* is PyMuPDF, imported throughout the project as `fitz`.

```mermaid
flowchart LR
    A["manipdf extract"] --> B["Typer command"]
    B --> C["Count input pages"]
    C --> D["Parse selection into indexes"]
    D --> E["Core extract_pages"]
    E --> F["PyMuPDF select and save"]
    F --> G["Output PDF"]
```

| Stop | Open | Look for |
| --- | --- | --- |
| 1 | [pyproject.toml](../pyproject.toml#L17-L21) | `manipdf` maps to `manipdf.cli.entrypoint:launch`. The installed command bypasses the root `main.py`. |
| 2 | [CLI launcher](../src/manipdf/cli/entrypoint.py#L5) | `launch()` prepares the process and calls the Typer application. Skip the Windows stream setup for now. |
| 3 | [extract command](../src/manipdf/cli/main.py#L132-L203) | Typer supplies paths and options. Find `max_pages`, `indices` and the branch for separate output files. Follow the combined-file branch first. |
| 4 | [get_page_count and parse_page_intervals](../src/manipdf/core/utils.py#L7-L67) | The first opens the PDF to get a bound. The second turns text into a validated list of indexes without opening a PDF. |
| 5 | [extract_pages](../src/manipdf/core/organization.py#L46-L50) | The engine opens the document again, selects pages in memory and saves to the destination. The context manager closes the document. |

**Why open the file twice?** One function reads a count for validation. The other owns the document it transforms. This keeps their responsibilities simple, at the cost of opening the same path twice. Count how often the code crosses the filesystem boundary before trying to optimize it.

**Debugger shortcut.** Set a breakpoint on `indices = utils.parse_page_intervals(...)` in `extract` and another on `doc.select(page_indices)` in `extract_pages`. Run [the CLI integration test](../tests/integration/test_cli.py#L98) under your debugger. Inspect `pages`, `max_pages`, `indices` and `page_indices`. The test uses `1,3`, so expect `[0, 2]` at the second breakpoint. Step over the library call and inspect `len(doc)` again.

**Review shortcut:** [§3.1 Existing boundaries](../MANIPDF_REPOSITORY_REVIEW.md#31-existing-boundaries). Read just the architecture diagram. The root [main.py](../main.py) is a development shortcut that routes an empty argument list or `--gui` to the desktop.

## 3. Find the algorithm that changes the answer

**10 minutes · Read [the parser](../src/manipdf/core/utils.py#L7-L59) and [the Sort caller](../src/manipdf/cli/main.py#L206-L236) together.**

Trace `3,1,3` by hand. The parser splits on commas, removes whitespace, recognizes ranges, checks page bounds and subtracts one from each page number. At this point the two commands have produced the same list.

```mermaid
flowchart TD
    A["Input 3,1,3"] --> B["Validate pages 1 through 3"]
    B --> C["Zero-based list: 2,0,2"]
    C --> D{"Sort and deduplicate?"}
    D -->|"Extract: yes"| E["Set removes repeats, sorted restores ascending order"]
    D -->|"Sort: no"| F["Preserve the original sequence"]
    E --> G["select receives 0,2"]
    F --> H["select receives 2,0,2"]
    G --> I["Pages 1 and 3"]
    H --> J["Pages 3, 1 and 3"]
```

[Extract](../src/manipdf/core/organization.py#L46) and [Sort](../src/manipdf/core/organization.py#L94) both call `doc.select(...)`. The difference comes from the parser's `sort_and_deduplicate` argument. Extract uses the default. Sort explicitly passes `False`.

**Try a variation.** Predict both results before running these commands.

```sh
uv run --locked python -c "from manipdf.core.utils import parse_page_intervals as parse; print(parse('4,2-3,2', 4))"
uv run --locked python -c "from manipdf.core.utils import parse_page_intervals as parse; print(parse('4,2-3,2', 4, False))"
```

<details>
<summary>Check your answer and the cost of the algorithm</summary>

The range expands to pages 2 and 3. The full sequence is 4, 2, 3, 2. The default returns `[1, 2, 3]`. Preserving order returns `[3, 1, 2, 1]`.

Let **k** be the number of expanded page references and **u** the number of unique pages. After reading the text, building the list takes O(k) space and time. The default adds expected O(k) set construction and at most O(u log u) sorting. A short expression such as `1-10000` can still create 10,000 entries. These costs describe Python's selection logic. Opening, rendering and saving the PDF have separate costs.

</details>

**Watch for an exception to the numbering rule.** CLI [Rotate](../src/manipdf/cli/main.py#L109-L129) uses zero-based `index:angle` pairs, so `0:90` targets the first page. The Sort help example containing zero conflicts with the parser. Trust [the bounds tests](../tests/unit/test_utils.py#L29) when examples disagree.

**Review shortcut:** [Software developer review, §4.3](../MANIPDF_REPOSITORY_REVIEW.md#4-software-developer-review). Search for “Make page selection predictable” to see the edge cases.

**20-minute checkpoint.** Close the files. Can you explain which function turns page numbers into indexes, which data structure removes duplicates and which call writes the PDF? If yes, you understand the main request path.

## 4. Learn the other algorithms from three small examples

**15 minutes · Spend about five minutes on each.** Look for what changes from one page to the next and what stays in memory.

### A. Place pages on a grid

Open [nup_pdf](../src/manipdf/core/organization.py#L100-L128) and [its test](../tests/unit/test_organization.py#L105). N-up places several source pages on one output sheet. The first source page supplies the sheet dimensions.

For a 2 × 2 handout, the outer loop advances four input pages per sheet. The inner loop uses the slot number `j` to determine the cell.

| Slot j | Row = j // 2 | Column = j % 2 | Location |
| ---: | ---: | ---: | --- |
| 0 | 0 | 0 | Top left |
| 1 | 0 | 1 | Top right |
| 2 | 1 | 0 | Bottom left |
| 3 | 1 | 1 | Bottom right |

Integer division counts complete rows. Remainder gives the position within the row. The code converts those coordinates into a `fitz.Rect` and calls `show_pdf_page` to place the source content. It stops when no input page remains.

**Check:** Five pages require two sheets. Page five occupies the top-left cell of the second sheet. Find the guard that prevents a request for page six.

### B. Render only what the user needs

Compare [get_pdf_thumbnails and preview_window](../src/manipdf/core/utils.py#L70-L93). The older helper iterates over every page. The windowed helper renders indexes from `start` to `min(total, start + size)`, excluding the end.

For a 200-page document, `start=195` and `size=12` produce five images. The result is a tuple containing the total count and a list of PNG byte strings. The caller therefore knows there are 200 pages without rendering all 200.

The scale is the smaller of `150 / width` and `200 / height`. Choosing the smaller ratio keeps both dimensions inside the thumbnail box while preserving the aspect ratio. The number of images returned is bounded by the window size. The cost of rendering any one page still depends on its contents.

**Check:** Read [the preview test](../tests/unit/test_preview.py). Which assertion protects the image dimensions? For the measured impact, see [benchmark guide §9](PERFORMANCE_BENCHMARKING.md#9-understand-the-earlier-200-page-results).

### C. Trace a page through OCR

Read [ocr_pdf](../src/manipdf/core/advanced.py#L27-L66) and [the fake OCR engine in its test](../tests/unit/test_advanced.py#L51). OCR means recognizing text in an image.

```mermaid
flowchart LR
    P["PDF page"] --> R["300 DPI pixels"]
    R --> I["Encoded bytes and Pillow image"]
    I --> T["Tesseract"]
    T --> B["One searchable PDF page as bytes"]
    B --> O["Append to the output document"]
```

ManiPDF manages the conversion and assembles the output. Tesseract performs recognition. Per-page processing limits how many raster images are needed at once, although the output document grows. The test supplies synthetic PDF bytes instead of invoking a real engine. It proves that ManiPDF assembles pages in order. Recognition accuracy needs a separate test.

**Check:** Explain why doubling both raster dimensions produces roughly four times as many pixels, and why the small preview path uses a different scale.

## 5. Understand the infrastructure in two passes

**15 minutes · Separate what happens while the app runs from what happens when you build it.**

### Pass A. How does a feature find its tools?

Start at [get_dependency_status](../src/manipdf/core/runtime.py#L300) in the bottom of the file. Run this read-only probe. It works even when no optional tools are installed.

```sh
uv run --locked python -c "from manipdf.core.runtime import get_dependency_status; print({name: info.source for name, info in get_dependency_status().items()})"
```

Follow only the Tesseract branch on your first pass.

1. [DependencyInfo](../src/manipdf/core/runtime.py#L17-L28) is an immutable record with a name, availability, optional path and source. A dictionary maps each name to one record.
2. [resolve_tesseract_cmd](../src/manipdf/core/runtime.py#L124-L141) checks bundled candidates, then the system command search path, then known locations. The first match wins. Failure returns `(None, "missing")`.
3. [configure_ocr_runtime](../src/manipdf/core/runtime.py#L274) configures the wrapper and language-data environment. Discovery answers “where is it?” Configuration changes what the process will use.
4. [The precedence test](../tests/unit/test_runtime.py#L123) simulates both a bundled and a system installation. Read how it controls the environment without installing real tools.

**Check:** A discovered executable can still lack the requested language data. Find where [the OCR code checks the language](../src/manipdf/core/advanced.py#L11).

### Pass B. How does the same code become an application?

| Read in order | Question to answer | Short answer |
| --- | --- | --- |
| [pyproject.toml](../pyproject.toml) and [uv.lock](../uv.lock) | What gets installed? | The manifest declares requirements, tool groups and launchers. The lockfile records resolved versions. Skim only the first few lines of the lockfile. |
| [fetch_vendors.py](../packaging/scripts/fetch_vendors.py#L439) | How are optional programs prepared? | A separate staging script gathers selected external tools and data under a vendor directory. Read its dispatcher only. |
| [manipdf.spec](../packaging/manipdf.spec#L19) | Why are there two executables? | One needs a terminal and the other opens a window. Separate analyses feed a shared directory. Find `MERGE`, the two `EXE` calls and `COLLECT`. |
| [build_bundle.py](../packaging/scripts/build_bundle.py) | How is a build checked? | The runner generates icons, invokes PyInstaller and starts the programs from outside the checkout. Read `smoke` first. |
| [runtime.py](../src/manipdf/core/runtime.py#L30-L61) | How do packaged programs locate files? | Frozen means packaged as an executable. Discovery checks the bundled runtime location and, when applicable, the executable's folder. |
| [ci.yml](../.github/workflows/ci.yml) | What happens on a push? | The Windows job checks style and types, runs tests, builds a wheel and exercises the native bundle. |

A **wheel** installs into Python. A **standalone bundle** contains the executables and their runtime. A **native installer** would place that bundle on the user's machine and manage shortcuts and removal. At this revision the native installer is still planned. You do not need to build anything to understand this distinction.

**Review shortcut:** [Software engineer review](../MANIPDF_REPOSITORY_REVIEW.md#5-software-engineer-review), §§5.2–5.3. Use the packaging diagram and dependency table only.

## 6. Learn to navigate a feature on your own

**10 minutes · Use tests as your map.**

| If you want to understand… | Open this function | Then check this behavior |
| --- | --- | --- |
| Combining documents | [merge_pdfs](../src/manipdf/core/organization.py#L6) | [Ordered inputs](../tests/unit/test_organization.py#L34). The engine receives a list of paths. |
| Image conversion | [pdf_to_images and extract_images_from_pdf](../src/manipdf/core/conversions.py#L22-L52) | [Conversion tests](../tests/unit/test_conversions.py). Rendering a page and retrieving an image embedded in it are different actions. |
| Text changes | [find_replace_text](../src/manipdf/core/modification.py#L47) | [Modification tests](../tests/unit/test_modification.py). Search returns rectangles, which drive redaction and replacement. |
| Redaction | [redact_text](../src/manipdf/core/security.py#L25) | [Security tests](../tests/unit/test_security.py). A saved file and a positive match count answer different questions. |
| Comparison | [compare_pdfs](../src/manipdf/core/advanced.py#L79) | [Unequal lengths](../tests/unit/test_advanced.py#L30). The loop stops at the shorter document. |
| Version reporting | [CLI callback](../src/manipdf/cli/main.py#L19) | [Version test](../tests/unit/test_version.py). Follow the value back to [version.py](../src/manipdf/core/version.py). |

**Your final exercise:** Pick Merge. In [the core function](../src/manipdf/core/organization.py#L6), find the list of input paths. In [the CLI caller](../src/manipdf/cli/main.py#L38), find who supplies the list. Then read [review §4.1](../MANIPDF_REPOSITORY_REVIEW.md#4-software-developer-review) about two different files called `report.pdf`.

Why can the core merge pass its tests while the desktop produces a wrong document? The desktop can lose path identity when rebuilding the order from display names. A correct core function will faithfully merge the wrong inputs. The most useful debugging question is **where did the data first become wrong?**

Run these focused tests to check the layers you just studied.

```sh
uv run --locked pytest -q tests/unit/test_utils.py tests/unit/test_organization.py tests/unit/test_preview.py
uv run --locked pytest -q tests/integration/test_cli.py::test_cli_extract_combined_separate_and_validation
uv run --locked pytest -q tests/unit/test_runtime.py::test_resolve_tesseract_bundled_takes_precedence_over_system
```

## Optional desktop bridge

**5 minutes · Stop after these three symbols.** No Qt styling knowledge is needed.

1. [ToolTab.run_task](../src/manipdf/gui/main.py#L685) accepts a function and its arguments, stores interface context and schedules a worker.
2. [PdfWorker.run](../src/manipdf/gui/main.py#L463) calls the function and sends a result or error back through a signal.
3. [SelectiveExtractTab](../src/manipdf/gui/main.py#L864) calls the same preview helper you studied. Search for `_generation`. If the user picks another PDF before an old result returns, the generation check prevents the old preview from replacing the new one.

Read [review §3.2](../MANIPDF_REPOSITORY_REVIEW.md#32-how-desktop-work-runs) for the sequence diagram. The next section describes a concurrency risk and a **proposed** worker process. The current code uses Qt's global thread pool. A per-tab busy flag does not serialize work across tabs.

## Data structures to remember

| Structure | Example in ManiPDF | Why it fits |
| --- | --- | --- |
| `Path` | Input or destination | Preserves the directory as well as the filename. A path alone does not keep a file open. |
| `list[int]` | `[2, 0, 2]` | A sequence of page indexes can preserve order and repetition. |
| `set[int]` | Unique page indexes | Removes repeats. Sorting supplies the document order. |
| `dict[int, int]` | `{0: 90, 2: 180}` | One angle per page index. A repeated key replaces its earlier value. |
| `tuple[int, list[bytes]]` | Total pages and encoded previews | Returns document metadata and a bounded batch together. |
| `dict[str, DependencyInfo]` | Status by tool name | Gives each tool a consistent record while allowing a missing path. |
| `fitz.Document`, `Page`, `Rect` | Document, page and region | The document owns the pages. Rectangles locate content. Keep page work inside the document's lifetime. |

## When you return to the code

Use the same five questions for any new feature. **What goes in? Where is it validated? Which structure represents it? Which library call does the work? Which test proves the output is correct?** If you can answer all five, move on. For a topic outside this route, use the [review's source index](../MANIPDF_REPOSITORY_REVIEW.md#83-traceability-index).

