# ManiPDF repository review

**Architecture, development, engineering and product assessment**
Reviewed 27 December 2026 · Version `0.2.1` · Branch `feat/phase-3-build-and-optimization` · Commit `c0855ae`

## Executive summary

**Keep the shared local PDF engine and the two interfaces. Fix document identity, output safety and work scheduling before promoting a general desktop release.** The most serious behavior I reproduced was a successful-looking merge that contained the wrong document. A user who picks two files called `report.pdf` from different folders can get two copies of the first report. The output opens and the page count looks right. A test that checks only those properties would pass.

ManiPDF already has a useful end-to-end product. A person can inspect pages in the desktop app, automate a similar operation in the terminal, and work locally with a shared Windows runtime. The strongest engineering choices are the separation of the PDF engine from the interfaces, the bounded Extract viewer, and verification of actual packaged programs outside the checkout. These are worth protecting.

The biggest remaining gap is the meaning of **success**. A valid PDF can contain the wrong source, omit unmatched pages, overwrite an earlier result or contain no redactions. A terminal command can finish successfully without producing the requested file. A successful bundle check says little about optional tools absent from the test machine. Each problem calls for a specific outcome check.

| Perspective | Principal finding | First decision |
| --- | --- | --- |
| Software architect | The adapters share the engine, but each owns part of the rules for validation, execution and reporting. | Give PDF execution a single owner and share operation rules at the adapter boundary. |
| Software developer | Display text serves as identity in Merge. Several page conventions and return types have leaked into interface code. | Bind list items to paths and give page selection a named policy. |
| Software engineer | The suite is broad, yet silent content errors and output collisions survive. | Test document content, pre-existing files, failures and overlapping requests. |
| Product manager | The product is most convincing for local document assembly and repeatable extraction. Some labels imply stronger guarantees than the code delivers. | Start with trustworthy assembly and extraction. Define what Compare and Redact can promise. |

### Recommended release decision

Continue development and controlled evaluation with generated or expendable files. Hold a broad release until the content and overwrite findings have regression tests, the application has a supported PDF execution model, and the release owner has reviewed distribution rights and the shipped artifact. Native installation remains a separate milestone. These are recommendations from this review, not a claim that the project has adopted new release rules.

### Reading guide

1. [Scope and evidence](#1-scope-and-evidence) explains the inventory, methods and limits.
2. [Product and capability map](#2-product-and-capability-map) compares the two interfaces.
3. [Software architect review](#3-software-architect-review) traces execution, boundaries and proposed changes.
4. [Software developer review](#4-software-developer-review) examines behavior and concrete defects.
5. [Software engineer review](#5-software-engineer-review) covers operations, testing, packaging and performance.
6. [Product manager review](#6-product-manager-review) sets out user journeys, priorities and validation.
7. [Delivery plan](#7-delivery-plan) links decisions to implementation and acceptance tests.
8. [Evidence and reproduction guide](#8-evidence-and-reproduction-guide) gives probes, file references and review limits.

## 1. Scope and evidence

### 1.1 What was examined

The baseline contained 64 tracked files. The review covered the tracked tree, current branch history, project metadata and lockfile, both user interfaces, PDF functions, build and vendor scripts, tests, CI, release documents, artwork references and contributor guidance. I inspected the built Windows directory and existing local performance measurements separately. Generated files, installed dependencies and the local Python environment are evidence about this machine, not part of the source inventory.

| Area | Files | Physical Python lines | What the count includes |
| --- | ---: | ---: | --- |
| [Core](src/manipdf/core) | 9 | 869 | PDF operations, page parsing, runtime discovery and version |
| [CLI](src/manipdf/cli) | 3 | 603 | Typer adapter and launch function |
| [GUI](src/manipdf/gui) | 5 | 2,485 | Main module, entry point and theme widget package |
| [Packaging scripts](packaging/scripts) | 2 | 581 | Vendor staging and native build runner, excluding the spec |
| [Tests](tests) | 19 | 2,613 | Shared fixtures and 18 test modules |

Counts include comments, whitespace and package initializers. The root dispatcher and the empty top-level package initializer are outside these subtotals. The 2,231-line [GUI module](src/manipdf/gui/main.py) accounts for about 90% of GUI Python lines. Its size matters because styling, scheduling, input state, dialogs and result interpretation change for different reasons. A line count alone does not establish a defect.

### 1.2 Evidence conventions

- **Reproduced** means a focused local experiment produced the stated result. The probes used disposable test data.
- **Observed** means the behavior is visible in tracked code, configuration or tests. An unexercised branch is identified where material.
- **Risk** means the code allows a situation whose frequency or outcome has not been established.
- **Proposal** means a design, acceptance test or product hypothesis. Diagrams explicitly marked proposed do not describe current implementation.

Local checks ran on Windows 11 with Python 3.12.16, PySide6 6.11.0, PyMuPDF 1.27.2.2, Typer 0.24.1 and PyInstaller 6.22.3. Ruff passed, strict mypy passed across 18 source files and **110 pytest cases passed** with Qt offscreen and the existing native bundle available. A passing test count is not a coverage percentage. No hosted CI status, customer usage data, legal determination or cross-platform certification is inferred.

### 1.3 Priority definitions

| Priority | Meaning in this review | Example |
| --- | --- | --- |
| P0 | Correct before recommending ordinary use with original documents. | A silently incorrect merge or unannounced replacement of an unrelated result. |
| P1 | Resolve before a broad release of the affected workflow. | Unsafe execution overlap, misleading completion messages or installation gaps. |
| P2 | Target after the contract is stable, or sooner when already touching the area. | A smaller sidebar asset, faster CLI imports or extracting a widget. |
| Decision | Product or distribution choice whose answer changes the work. | Which optional engines ship in the default download? |

Severity reflects possible impact and how easily a user can detect the problem. No incident frequency has been measured.

## 2. Product and capability map

### 2.1 What a user gets today

There are five desktop panels with 20 tool tabs. The CLI declares 21 commands, including the GUI launcher. Similar counts hide differences. For example, the CLI can call LibreOffice and extract embedded images. The desktop can preview selected pages and offers an interactive file list. There is no persistent document workspace shared across tools. A path to a saved result connects one operation to the next.

```mermaid
flowchart LR
    User["Desktop user"] --> GUI["PySide6 desktop"]
    Script["Terminal user or script"] --> CLI["Typer CLI"]
    CLI -->|"gui command"| GUI
    GUI --> Core["Local PDF functions"]
    CLI --> Core
    Files["Local input files"] --> Core
    Core --> Output["PDFs and images on disk"]
    Core -->|"OCR"| OCR["Tesseract and language data"]
    Core -->|"Office conversion"| LO["LibreOffice"]
    OCR --> Output
    LO --> Output
```

The diagram describes processing dependencies. It does not imply a central controller, a web service or a database. Vendor acquisition happens separately at build or staging time.

### 2.2 Capability matrix

The table follows [CLI registration](src/manipdf/cli/main.py), [desktop panel construction](src/manipdf/gui/main.py#L1266) and the functions actually invoked. It separates user-visible behavior from planned features.

| Job | Desktop | CLI | Important behavior |
| --- | --- | --- | --- |
| Combine PDFs | Merge | `merge` | The desktop reconstructs order by filename. CLI passes paths in argument order. |
| Make individual files | Split | `split` | Writes `page_1.pdf`, `page_2.pdf` and so on into a directory. |
| Remove pages | Delete | `delete` | One-based intervals. Deleting every page reaches a save error. |
| Select pages | Extract with previews | `extract` | Sorts and deduplicates. Separate mode names outputs from the input stem and original page number. |
| Reorder pages | Sort | `sort` | Selection preserves order and duplicates. It can omit pages. |
| Set orientation | Rotate | `rotate` | GUI accepts one-based ranges and one angle. CLI accepts zero-based index and angle pairs. |
| Handouts | N-up | `nup` | Uses the first page as the sheet template. Desktop limits rows and columns to 1–10. |
| Apply a stamp | Overlay | `overlay` | Uses the first page of the overlay file on every input page. |
| Protect a document | Encrypt | `encrypt` | One password supplied to the engine for both user and owner roles. |
| Open a protected copy | Decrypt | `decrypt` | A failed authentication returns false. An unencrypted input can still produce a copy. |
| Remove searchable text | Redact | `redact` | Searches for a specific string. No automatic image or metadata inspection. |
| Add visible text | Watermark | `watermark` | Adds text to a page rectangle. Appearance depends on fit and source geometry. |
| Replace text | Edit Text | `edit-text` | Works through redaction and replacement. It does not reflow the document. |
| Add numbering | Page Numbers | `number` | The core supports a format string. The GUI exposes a field for it. |
| Repack a document | Compress | `compress` | Cleans and deflates PDF content. Size reduction varies by input. |
| Assemble images | Images to PDF | `to-pdf` | CLI accepts selected files and directories, sorting supported images within each directory. |
| Convert Office documents | No dedicated tab | `to-pdf` | Uses LibreOffice for a single non-image input. The requested parent directory controls placement. |
| Render or extract images | PDF to Images | `from-pdf` | CLI distinguishes rendered pages from embedded images with `--extract`. |
| Recognize scans | OCR | `ocr` | Desktop uses default English. CLI exposes `--lang`. Requires a functioning external engine. |
| Inspect two versions | Compare | `compare` | Overlays page pairs up to the length of the shorter file. |
| Start with empty pages | Create Blank | `blank` | Core accepts paper size. The ordinary CLI exposes page count and output. |

### 2.3 Where the experience is strongest

A user can take a long PDF, look at previews, select a few pages, save them together or separately and continue in the terminal. The core accepts ordinary paths, so the same results can be inspected with an independent viewer. The simplest high-value demonstration is a six-page input, a three-page selection and a numbered output as shown in the [README](README.md#command-line).

A less obvious strength is the ability to work without Tesseract, LibreOffice or browser assets for ordinary page operations. Preserve that property in packaging and onboarding. Installing a page organizer should not require users to understand OCR language packs.

## 3. Software architect review

### 3.1 Existing boundaries

ManiPDF is one local codebase with two adapters and a set of domain modules. The root launcher dispatches. Both installed entry points call freeze support. The CLI sets a stable program name and configures available Windows output streams. The GUI launches with a Windows application identity and delegates to Qt. A frozen `manipdf gui` invokes the sibling desktop program. This split allows a normal console process and a windowed process to share an installation directory.

```mermaid
flowchart TB
    Dev["main.py"] -->|"no args or --gui"| GE["GUI entrypoint"]
    Dev -->|"command arguments"| CE["CLI entrypoint"]
    Shell["manipdf"] --> CE
    OS["manipdf-gui"] --> GE
    GE --> Win["MainWindow and panels"]
    CE --> Commands["Typer commands"]
    Win --> Tasks["ToolTab and PdfWorker"]
    Win -->|"some synchronous checks"| Parse["Page selection and count"]
    Commands --> Parse
    Tasks --> Ops["Organization, security, modification, conversions, advanced"]
    Commands --> Ops
    Tasks --> Preview["Preview window"]
    Parse --> Engine["PyMuPDF"]
    Preview --> Engine
    Ops --> Engine
    Ops --> Resolve["Runtime discovery"]
    Resolve --> Vendors["Bundled files and system tools"]
```

**Preserve the dependency direction.** Core code has no Qt or Typer imports. Tests can open outputs and evaluate the engine without driving a desktop. Conversely, the adapters currently decide when inputs are valid, which parameters can be omitted, whether a result counts as success and what information to present. A future third adapter would have to discover many of those rules independently.

**Avoid a broad framework rewrite.** The next architectural improvement can be one small operation at a time. A single request definition for page selection, a shared output policy and one execution owner address concrete failures. A service layer for every function, plugin discovery or a remote backend would add work with no demonstrated user benefit.

### 3.2 How desktop work runs

[WorkerSignals and PdfWorker](src/manipdf/gui/main.py#L458) wrap an arbitrary callable. [ToolTab](src/manipdf/gui/main.py#L674) records the active button, its text, a busy flag and a context dictionary. It strips GUI metadata from worker arguments, disables the action button and schedules a runnable in Qt's global pool. On either signal it restores the UI before invoking an operation-specific handler.

```mermaid
sequenceDiagram
    actor U as User
    participant T as ToolTab
    participant Q as Global thread pool
    participant P as PDF function
    participant V as View
    U->>T: Choose inputs and run
    T->>T: Check this tab and record context
    T->>V: Disable button and show busy cursor
    T->>Q: Submit PdfWorker
    Q->>P: Call with operation arguments
    alt Function returns
        P-->>Q: Result
        Q-->>T: finished with result
        T->>V: Restore controls and handle result
    else Function raises
        P-->>Q: Exception
        Q-->>T: error with message
        T->>V: Restore controls and show feedback
    end
```

The distinction between a completed call and a successful task matters. Decryption can return false. Redaction can return zero. A list of output paths can be empty. A generic completion signal cannot by itself tell the user what happened.

### 3.3 A1 · P1 · Give native PDF work a single owner

The current busy flag protects one tab. A user can start OCR, switch to another panel and initiate a merge or preview. The global pool can run more than one callable. Separately, [PageActionTab](src/manipdf/gui/main.py#L1210) opens a document for its page count on the GUI thread. Two independent file paths do not remove the engine-level constraint.

PyMuPDF documents that using the library across multiple threads is unsupported and can produce incorrect behavior or a process crash. [PyMuPDF multiprocessing guidance](https://pymupdf.readthedocs.io/en/latest/recipes-multiprocessing.html). This review identified reachable overlapping calls. It did not reproduce a native crash or deliberately stress unsupported concurrency.

**Proposed first implementation.** Route every desktop PyMuPDF call, including page counts, through one dedicated long-lived execution context. A single child process running PDF calls on its main thread offers a clear boundary. Queue job descriptions rather than Qt objects or open documents. Send paths, validated options and IDs. Return ordinary values, small preview buffers or structured errors. Keep GUI updates on Qt's main thread. If a smaller interim design uses a dedicated thread, verify exclusive engine ownership including initialization and shutdown. A per-tab lock or an arbitrary pool of one-off threads is insufficient evidence of ownership.

```mermaid
flowchart LR
    subgraph UI["Proposed desktop boundary"]
        Tabs["Tool tabs"] --> Snapshot["Snapshot request and destination"]
        Snapshot --> Queue["Queue and coalesce previews"]
        Queue -->|"one job at a time"| Bridge["Process boundary"]
        Events["Qt result handling"] --> Tabs
    end
    subgraph Worker["Proposed PDF worker process"]
        Execute["Validate and execute"]
        Execute --> Preview["Return small preview buffers"]
        Execute --> Publish["Validate and publish files"]
    end
    Bridge --> Execute
    Preview --> Events
    Publish --> Events
```

| Option | Upside | Cost and verification |
| --- | --- | --- |
| One dedicated process | Isolates native state and permits recovery after worker failure. | Startup and message transfer. Test Windows spawn, freeze support, shutdown and orphan cleanup. |
| One exclusive in-process owner | Lower initial implementation cost and no buffer transfer across processes. | Audit every library call and thread affinity. A native failure can terminate the desktop. |
| Multiple processes | May improve throughput on independent CPU-heavy files. | Higher memory peaks, contention, cancellation and ordering complexity. Defer until there is workload evidence. |

For the first iteration queue a second export visibly, discard obsolete preview requests before they start and avoid interrupting publication. Distinguish an obsolete viewer result from a user-cancelled export. Verify a frozen launch cannot recursively start more windows. The ordinary CLI can remain synchronous in its own process.

### 3.4 A2 · P1 · Share the operation contract

A practical first use case is **extract selected pages**. Represent the source, selection, destination, output mode and collision policy explicitly. Parse one-based input once and pass zero-based indices into the existing engine. Specify whether ordering and repetitions matter. Return the written paths, page count and warnings. The renderer decides how to display them.

| Contract element | Current examples | Proposed rule |
| --- | --- | --- |
| Inputs | A mutable list on a tab or positional CLI arguments | Copy paths and options at submission. Keep display labels separate. |
| Selection | Boolean `sort_and_deduplicate` and free-form strings | Name the two behaviors, such as unique ascending selection and ordered sequence. |
| Destination | A directory or a file depending on flags | Reject an incompatible combination before opening an output. |
| Result | `None`, a count, a boolean, a path or a list | Map these at a shared boundary to outputs, affected count and explicit warnings. |
| Failure | Exceptions, callbacks, status messages | Expose a short category, safe message and optional repair suggestion. Keep diagnostic detail separate. |

A shared contract need not force all core functions to change their return types at once. Wrap one operation, compare CLI and GUI outputs using identical fixtures and expand once the rule reduces duplication.

### 3.5 A3 · P0 · Treat output publication as part of the operation

Current functions tend to write directly to their final paths. Directory outputs are especially vulnerable because the user chooses a folder and never sees each conflicting filename. An exception midway can leave a mixture of earlier files and new results. A path reported as successful may exist from an earlier attempt.

```mermaid
flowchart TD
    A["Proposed output plan"] --> B["Resolve inputs and all destination names"]
    B --> C{"Collision or input alias?"}
    C -->|"Yes"| D["Fail safely or ask for a new destination"]
    C -->|"No"| E["Write to a staging location"]
    E --> F{"Can each result be reopened and checked?"}
    F -->|"No"| G["Clean staged files and report failure"]
    F -->|"Yes"| H["Publish with the selected collision policy"]
    H --> I{"All files published?"}
    I -->|"Yes"| J["Report exact output paths and counts"]
    I -->|"No"| K["Report partial results and recovery options"]
```

For a single file, stage beside the destination and use a publication primitive appropriate to the overwrite policy. A replacement operation can overwrite a file that appeared after preflight. A no-overwrite mode needs an exclusive publication guarantee. For multiple outputs prefer a fresh destination directory when the user can accept one. Publishing several individual files to an existing folder is not a single atomic operation. Report which were written. Never delete pre-existing user files during rollback.

The smallest safe change is a preflight for Split and separate Extract, explicit collision behavior and tests that verify an existing file's bytes survive cancellation. Then address image exports, output aliases and failures during publication.


## 4. Software developer review

### 4.1 D1 · P0 · Merge can substitute the wrong document

**Reproduced.** [MergeTab.add_files and run](src/manipdf/gui/main.py#L778) maintain two representations. The backing list contains paths. The widget displays only each basename. At submission the code walks visible rows and chooses the first path whose name matches. The first match wins on every row. Two reports from different folders are distinct on disk and indistinguishable in the lookup.

```mermaid
flowchart LR
    X["A/report.pdf with marker 0"] --> R1["Row 1 shows report.pdf"]
    Y["B/report.pdf with marker 1"] --> R2["Row 2 shows report.pdf"]
    R1 --> First["First matching basename"]
    R2 --> First
    First --> Actual["Actual output markers 0, 0"]
    X -.-> Expected["Expected output markers 0, 1"]
    Y -.-> Expected
```

I created two one-page documents in separate temporary directories. I intercepted the GUI's worker submission, then ran the actual merge function with its submitted arguments. The resulting PDF contained markers `0, 0`. This isolates input mapping from scheduling and the merge engine. It does not rely on comparing filenames alone.

**Fix.** Store the full path in each item's `Qt.ItemDataRole.UserRole`. Display the basename and enough parent context to distinguish collisions. Build the ordered list from the actual items at submission. Keep a set only if duplicate prevention is a deliberate rule. This replaces a nested lookup with a single pass and removes two sources of truth.

**Acceptance.** Add A then B, verify both markers, reverse the rows and verify B then A. Repeat with the same basename under Unicode directories, remove one row and confirm the remaining path. Decide separately whether adding the exact same file twice should duplicate its pages.

### 4.2 D2 · P0 · Existing output files are vulnerable

**Reproduced.** I placed a disposable sentinel at `page_1.pdf` in an existing output folder. Calling [split_pdf](src/manipdf/core/organization.py#L15) replaced it with a PDF. No preflight or collision prompt was involved. The CLI can be used in a loop over multiple inputs, so a second split into the same folder can replace a previous document's pages while retaining stale files from a longer input.

[Separate extraction](src/manipdf/core/organization.py#L50) uses a more descriptive filename, but the same stem and page number still collide. [Rendered page and embedded image exports](src/manipdf/core/conversions.py#L21) also use predictable names. Those adjacent cases are code observations. I reproduced the overwrite specifically on Split.

**Product rule to decide.** Fail without modifying existing files by default. Offer an explicit replace choice, a new subdirectory or a different name. Make the CLI non-interactive by default for conflicts. Test both an existing first file and an existing last file, since discovering the last collision after writing page one is already too late.

### 4.3 D3 · P1 · Make page selection predictable

[parse_page_intervals](src/manipdf/core/utils.py#L7) translates one-based text into zero-based values. It accepts ranges and numbers, strips whitespace and skips empty components. The default sorts unique indices. Sort opts out of both transformations. The GUI's Extract validator uses a separate expression to color its input, while submission uses the parser. The two checks can disagree.

| Case on a three-page file | Actual result | Interpretation |
| --- | --- | --- |
| `extract --pages "3,1,3"` | Pages 1 and 3 | Confirmed. Unique ascending selection. |
| `sort --order "3,1,3"` | Pages 3, 1 and 3 | Confirmed. Order and repetitions preserved. |
| `sort --order "2,0,1"` | Exit 1, page zero out of bounds | Confirmed. This exact invalid example is suggested by [CLI help](src/manipdf/cli/main.py#L206). |
| `extract --pages "1,,2"` | Pages 1 and 2 | Confirmed. Empty tokens are silently skipped. |
| `delete --pages "1-3"` | Exit 1, cannot save with zero pages | Confirmed. The error arrives at save time. |
| `rotate --pages "0:90"` | Sets the first page to 90 degrees | Existing CLI convention. The desktop asks for page 1. |
| `rotate --pages "1"` | Unhandled value error in the command runner | Confirmed. Missing angle separator. |

**Compatibility plan.** Correct the help text immediately. Keep the existing rotation syntax working for scripts. If the project wants one-based rotation, introduce an explicit alternate form with a separate angle option and examples. Never guess the numbering convention by looking for a zero. A request for page 1 is valid in both systems and identifies different pages.

Expose normalized selections before saving when the resulting order differs from what the user typed. For a combined Extract, a short summary such as “2 pages selected, in document order” can prevent a mistaken assumption that Sort and Extract are interchangeable.

### 4.4 D4 · P1 · Validate inputs before the engine runs

[The N-up engine](src/manipdf/core/organization.py#L100) derives cell dimensions from row and column counts. Desktop spin boxes enforce a range. The CLI options are integer values without equivalent minimum checks. The same pattern appears in blank document creation.

| Probe | Observed outcome | Better boundary |
| --- | --- | --- |
| `nup --rows 0` | Division by zero | Reject nonpositive dimensions before opening the source. Check again in the core for direct callers. |
| `blank --pages 0` | A zero-page save raises a value error | Require a positive count and explain the allowable range. |
| Empty directory passed to `to-pdf` | Exit 0, warning, no requested output | Make the no-input outcome explicit. Choose a nonzero exit for an unmet conversion request. |
| Different Office output basename | CLI forwards only the requested parent directory | Return and report the actual generated file, or publish it under the requested name. |
| An unmatched redaction term | Exit 0 and a newly saved, unchanged example | Distinguish zero matches from successful removal. |

Use constrained Typer options for immediate feedback and repeat safety-critical invariants in shared functions. Prefer a small exception hierarchy for invalid input, missing tool, failed operation and output conflict. A thin command wrapper can translate them to consistent messages and process exits. Avoid catching an intentional Typer exit inside a broad exception block, as can happen in [Extract](src/manipdf/cli/main.py#L163).

**Proposed CLI contract.** Successful commands identify what was written. Warnings state when work was intentionally skipped. Diagnostics go to standard error, and invalid requests do not leave a plausible success artifact. Document any exit-code changes as a compatibility change. Test stdout, stderr, return code and filesystem state together.

### 4.5 D5 · P1 · Close every document on every path

Several engine functions use context managers well. [OCR](src/manipdf/core/advanced.py#L27) scopes the input, assembled output and individual page PDFs. In contrast, merge results, temporary split documents, N-up documents, blank outputs and comparison inputs have explicit closes at the end of normal execution. [images_to_pdf](src/manipdf/core/conversions.py#L10) opens an image document per iteration without an explicit close for that object.

**Reproduced on Windows.** I held the traceback from a zero-row N-up failure and attempted to rename the temporary input. Windows returned sharing error 32. The rename succeeded after exception cleanup and garbage collection. This shows a handle can outlive the failed operation. It does not establish a permanent leak on every invocation.

Prefer nested context managers for known lifetimes and an exit stack for a variable number of simultaneously open resources. Convert and close one image source before advancing to the next. Keep exception messages separate from long-lived exception objects. Test by forcing an intermediate error and immediately renaming both the source and any staged destination while the exception is still referenced.

| Module | Resource boundary to review | Test to add |
| --- | --- | --- |
| [organization.py](src/manipdf/core/organization.py) | Destination documents and per-page temporary documents | Deny a later output and verify that earlier sources can be moved. |
| [conversions.py](src/manipdf/core/conversions.py) | Source image, converted page PDF and final document | Fail the second image in a batch and reopen the first immediately. |
| [advanced.py](src/manipdf/core/advanced.py) | Comparison inputs, raster images and assembled document | Fail to open the second comparison input and verify release of the first. |
| [modification.py](src/manipdf/core/modification.py) | Text placement and post-save validation | Use a tiny page and very long text, then check the actual output content. |

### 4.6 D6 · P1 · Report what the operation actually did

**Redaction.** [The engine](src/manipdf/core/security.py#L24) searches text, adds annotations, applies them and returns a count. The desktop's generic success path clears the input and reports a path without interpreting that count. The CLI includes the searched text in its completion line. In a shared terminal or captured job log the exact phrase a user intended to remove can be visible.

Show matches and affected pages. Use a distinct zero-match state. Omit the term from completion logs by default. Explain that scanned text, metadata, file attachments and other representations require separate review. The existing test verifies disappearance from a page text search. It cannot certify complete document sanitization. Avoid using confidential documents in bug reports.

**Comparison.** [compare_pdfs](src/manipdf/core/advanced.py#L80) places both pages into the same rectangle using the first document's dimensions. It uses the shorter length and supplies no explicit color transform despite the docstring. The [unequal-length test](tests/unit/test_advanced.py#L29) deliberately expects one result page from three versus one. This is an established behavior that needs a product decision. An immediate improvement is to label it “Overlay comparison”, report the unmatched page count and warn when dimensions differ. A later visual difference engine would need its own accuracy criteria.

**Modification.** [find_replace_text](src/manipdf/core/modification.py#L47) uses redaction replacement. Match counts do not establish that a longer replacement fit. Page numbers and watermarks use text boxes without interpreting the placement return value. Include fixtures with narrow pages, long strings and multilingual text. Reopen and inspect the text in addition to rendering representative pages.

**Office conversion.** The isolated temporary LibreOffice profile and timeout in [office_to_pdf](src/manipdf/core/conversions.py#L54) are useful safeguards. The function constructs the expected output path on a successful process return. Verify a new file was actually produced in a fresh directory, open it, and only then publish it. A pre-existing file at the expected location must not make a failed conversion look successful.

### 4.7 D7 · P2 · Reduce the number of reasons to edit the main window module

The GUI already contains reusable field, layout and action helpers. The [theme toggle](src/manipdf/gui/widgets/theme_toggle.py) is a good example of a separate widget with its own drawing and state. In [gui/main.py](src/manipdf/gui/main.py) there are 69 occurrences of `type: ignore`. Several belong to attributes attached dynamically to generic tabs. This limits the value of strict checking exactly where callbacks and state cross boundaries.

| Extraction order | Responsibility | Preserve during the move |
| --- | --- | --- |
| 1 | File-drop and path-list widgets | Selection order, local-file filtering, accessibility and existing signals. |
| 2 | Worker lifecycle and operation results | Busy cleanup, callback order, error behavior and stale-result protection. |
| 3 | Extract viewer | Page-window policy, page labels, bounded rendering, selection and scrolling. |
| 4 | Individual panel modules | Current order, keyboard behavior, dark and light themes and public imports used by tests. |
| 5 | Theme tokens and stylesheets | Fusion style, contrast, HiDPI glyphs and readable controls in both modes. |

Move one component with its tests. Keep compatibility imports temporarily if needed. Replace dynamic attributes with explicit typed state as each tab moves. Avoid splitting the file in the same change that alters job scheduling, because a regression would become harder to isolate.

**Specific state hazard.** [Images to PDF](src/manipdf/gui/main.py#L1773) appends paths to a list and passes that list to a worker. The button is disabled while the drop zone can still receive input. Copy the list at submission and bind any reset to the request that completed. The same rule applies when someone selects a new file before an old callback returns.

**Input affordance.** [FileDropZone](src/manipdf/gui/main.py#L572) offers a PDF-oriented picker even when the caller wants images. Its drop path converts URLs to local paths and truncates multiple files for single-file tools. Let each caller specify accepted formats and multiplicity. Reject nonlocal URLs before conversion and tell users why any files were ignored.

### 4.8 D8 · Preserve the preview design and close its lifecycle gaps

The viewer calculates the first visible index from a 190-pixel stride. It estimates the visible count, requests a bounded strip with overscan and uses a timer to wait 80 ms after scroll changes. [preview_window](src/manipdf/core/utils.py#L79) renders directly to fit 150 by 200 pixels. Only the requested images are returned. The full-width placeholder makes later pages reachable without creating a widget for every page.

```mermaid
sequenceDiagram
    actor U as User
    participant V as Extract tab
    participant W as Preview worker
    participant P as PDF engine
    U->>V: Open document A
    V->>W: Request A with generation 1
    U->>V: Select document B before A completes
    V->>V: Advance generation to 2 and clear view
    W->>P: Read page count and requested images
    W-->>V: Result for generation 1
    V->>V: Discard stale result
    V->>W: Request B with generation 2
    W-->>V: Result for generation 2
    V->>V: Populate only the current strip
    U->>V: Scroll near the final page
    V->>V: Debounce and check covered range
    V->>W: Request another window if required
```

This design is preferable to requesting every thumbnail. Keep [the rapid-switch and scroll test](tests/e2e/test_gui_workflows_e2e.py#L207). Add failure of A followed by success of B, rapid reverse scrolling, resize during a pending request and closing the window during rendering. Check exactly which page labels and images survive. A stale request can still consume work even if its result is discarded. Coalescing pending previews can reduce that waste.

The full-document `get_pdf_thumbnails` helper still exists and has tests. Keep its current callers explicit. New interactive tools should default to bounded windows. Add a small cache only if repeated reverse scrolling is measurably slow. Key any cache by document revision, page and image dimensions, bound its memory and clear it when the document changes.

## 5. Software engineer review

### 5.1 E1 · Verification strategy and blind spots

The suite separates core behavior, adapter wiring and full workflows. The [shared fixtures](tests/conftest.py) generate small documents and provide a fallback for a missing local book PDF. This makes most checks independent of external test files. A locally present book can still change what a workflow exercises. Use fixed synthetic documents for assertions that depend on exact content and keep large real documents as separately identified compatibility tests.

| Layer | Existing evidence | High-value addition |
| --- | --- | --- |
| [Unit tests](tests/unit) | Real file transformations, parser bounds, theme behavior, dependency resolution and startup dispatch. | Failure-path handle release, malformed values, missing glyphs, no-op results and repeated folder exports. |
| [CLI integration](tests/integration/test_cli.py) | Typer runner checks, missing inputs, language and tool mocks, output existence. | Test every help example, verify stream separation and assert output contents after every reported success. |
| [GUI integration](tests/integration/test_gui_layout.py) | Main window, theme toggle, icons, layout bounds and control behavior. | File identity, tab switching during work, keyboard navigation and high-DPI screenshots with long labels. |
| [CLI workflows](tests/e2e/test_cli_workflows_e2e.py) | Four multi-operation tests use actual Python subprocesses. | Run the installed wheel and the frozen command on the same fixtures outside the checkout. |
| [GUI workflows](tests/e2e/test_gui_workflows_e2e.py) | Six workflows include actual workers, selection changes and scrolling. | Same-name merge, cancellation, overlapping panel activity and closing the window during export. |
| [Frozen workflow](tests/e2e/test_frozen_bundle_e2e.py) | Executes the build runner's smoke function if a bundle exists. | Independent packaged-content checks, clean-machine install tests and a real selected-page export. |

The frozen pytest case and the build runner share a smoke function. This is useful reuse, but running that function twice provides limited additional evidence. In CI, reserve one invocation for basic launch checks and make the second test exercise a different failure mode or content workflow. A bundle absent from a local checkout is a reasonable skip. A missing artifact after an explicit build should fail the build job.

**What the 110 cases do not prove.** A suite can assert a truncated comparison, a valid path returned by a mocked Office converter and a newly generated PDF while overlooking data a user expected to preserve. Coverage should be judged against decisions and outcomes. Each high-priority defect in this report has a negative test that would have caught it.

### 5.2 E2 · Packaging architecture and deployment status

[Project metadata](pyproject.toml) declares Python 3.12 or later. The [development interpreter pin](.python-version) is 3.12.16. The development group includes packaging tools. A consumer installing the normal wheel does not need Ruff, mypy, pytest or PyInstaller to process documents. The [lockfile](uv.lock) captures the resolved environment for uv. A normal pip installation can select different versions within declared bounds.

```mermaid
flowchart TD
    Src["Source and project metadata"] --> Wheel["Hatchling wheel"]
    Src --> Spec["PyInstaller spec"]
    Logo["ManiPDF_Logo.png"] --> Wheel
    Logo --> Icons["ICO or ICNS generated by runner"]
    Icons --> Spec
    Vendor["Optional staged vendor directory"] --> Spec
    Spec --> GUI["Windowed desktop executable"]
    Spec --> CLI["Console executable"]
    GUI --> Collect["One COLLECT directory"]
    CLI --> Collect
    Collect --> Windows["Windows folder with shared _internal"]
    Collect --> Linux["Linux folder to validate"]
    Collect --> Mac["macOS app to validate"]
    Windows -.-> NSIS["Planned Windows installer"]
    Linux -.-> Deb["Planned Linux distribution"]
    Mac -.-> Pkg["Planned macOS installer"]
```

The [spec](packaging/manipdf.spec) uses separate analyses, excludes Qt from the CLI, merges common dependencies and collects both executables into one directory. The names differ by more than letter case. The CLI can start the sibling desktop process without loading Qt in ordinary commands. The shared directory does not prove that every byte of each Python archive is deduplicated. Inspect actual artifacts before promising a fixed size saving.

The [build runner](packaging/scripts/build_bundle.py) generates platform icons, invokes PyInstaller and runs commands from a temporary directory. It checks help, version, blank output signature, invalid-command handling and offscreen GUI startup with image availability. The build removes and replaces generated output through PyInstaller. A directory that contains hand-edited artifacts is a poor place to store release evidence.

| Milestone | Evidence in this revision | Remaining work |
| --- | --- | --- |
| Desktop structure and themes | Shared controls, segmented theme widget, two themes, offscreen tests. | Native accessibility and screen-size verification. |
| Runtime discovery | Resolvers and staging script exist with mocked tests. | Certify complete, runnable payloads for each target. |
| On-demand dependency installation | Described in [distribution plans](docs/plans/DISTRIBUTION_PHASES_PLAN.md). | No installed dependency manager or desktop download flow was found. |
| Dual executable build | Windows bundle and launcher tests available. | Validate macOS app structure and native Linux output. |
| Native installers | [Windows](docs/plans/windows-nsis.md) and [macOS](docs/plans/macos-dmg.md) design notes. | Produce, install, upgrade, repair and uninstall corresponding packages. |
| Automation | A [Windows CI workflow](.github/workflows/ci.yml) exists. | Verify hosted results, native jobs and a separate release publication process. |

**One installation, two interfaces.** The future Windows installer should deploy the complete directory once, register an application entry, point shortcuts at `manipdf-gui.exe`, and let a newly opened terminal resolve `manipdf.exe`. Keep the CLI alongside its runtime. Test a second installation, upgrade, paths with spaces, an existing command of the same name and removal of only installer-owned settings. Decide between per-user and machine-wide scope before coding. The Windows plan mentions LocalAppData while the master roadmap describes Program Files. Those choices imply different permissions, update paths and support needs.

### 5.3 E3 · Optional dependencies and supply of build inputs

[Runtime resolution](src/manipdf/core/runtime.py) is centralized and standard-library based. When frozen, the root is generally the PyInstaller extraction or runtime directory. A vendor folder beside the executable is another candidate. In source mode, discovery walks parent directories for project metadata. The details differ by dependency.

```mermaid
flowchart TD
    Request["Feature requests an external capability"] --> Bundle{"Recognized bundled files?"}
    Bundle -->|"Yes"| Found["Return path and bundled source"]
    Bundle -->|"No"| Local{"Environment, PATH or known system location?"}
    Local -->|"Yes"| Sys["Return path and system source"]
    Local -->|"No"| Missing["Return missing status"]
    Found --> Use["Feature-specific setup"]
    Sys --> Use
    Use --> Run["Invoke engine and inspect result"]
    Missing --> Explain["Explain missing requirement"]
```

| Capability | Observed discovery behavior | Operational concern |
| --- | --- | --- |
| Tesseract | Bundled executable, system command lookup, OS defaults. | File presence alone does not verify linked libraries or successful execution. |
| Language data | Bundled data, environment, nearby folders and defaults. | Discovering some trained data does not prove that the requested language is available. |
| LibreOffice | Bundled platform layout, then `soffice` or `libreoffice` and known installations. | Actual executable name depends on discovery. An isolated profile helps concurrent invocations. |
| Playwright | Nonempty bundled folder, environment or browser cache. | A nonempty folder does not prove that Chromium works or that a shipped feature uses it. |

The local status probe returned **missing** for all four. The Python Playwright module was also absent. The [staging script](packaging/scripts/fetch_vendors.py#L169) invokes that module for its default browser step. [Strict builds](packaging/scripts/build_bundle.py) require bundled Tesseract, trained data and Playwright. The current CLI and desktop expose no browser-based conversion tool. I found no direct application use of the Playwright configurator outside its definition. Conditional RapidOCR and ONNX collection in the spec does not make either engine available as an OCR choice in the application.

**Recommendation.** Define a named capability list for each artifact. A base build can support local PDF and image operations. An OCR-enabled build should prove that a known scan yields expected text. Add a browser payload only when there is a user-facing browser workload or another documented requirement. If strict packaging continues to require Playwright, define its staging dependency and a real validation step. Resolve this before promising an all-in-one download.

**Build provenance.** [Language staging](packaging/scripts/fetch_vendors.py#L133) downloads from a moving branch, writes a partial file and promotes it on completion. The manifest records component names, platform, counts and sizes. It does not establish a pinned version or verified digest for each external model. The script can copy local binaries and sibling libraries, so two machines with the same Python lockfile can produce different bundles. Maintain a reviewed list of origins, versions, expected digests and redistribution notices. Validate archives before extraction, reject entries outside the intended destination, stage to a new directory, verify the result and retain the last working copy on failure.

**Dependency hygiene.** `pypdf` and `pdf2image` appear in the runtime requirements. I found no direct imports in the tracked source or tests. Confirm indirect use and documented integrations before removing either. Compare clean installation size and command startup after an isolated change. The presence of a declared dependency does not prove that PyInstaller bundled it.

### 5.4 E4 · Resource use and measured performance

The existing local Phase 3 benchmark compared `9872c06` against the subsequent blueprint and branding changes. It ran seven measured fresh processes per version after warm-up, alternated order, used a synthetic 200-page text PDF and Qt offscreen, and omitted vendor payloads. These historical local results are reproduced here because their raw files live under ignored build output. The present review repeated the functional suite, not the full timing run.

| Metric | Earlier build | Reviewed implementation | Interpretation |
| --- | ---: | ---: | --- |
| Frozen CLI help, median | 701 ms | 670 ms | Process startup dominates a short command. |
| Frozen extraction of 100 pages | 622 ms | 584 ms | Includes process startup and writing. |
| Frozen GUI launch through exit | 938 ms | 852 ms | Includes teardown and is not a time-to-interaction measurement. |
| Source GUI through first event processing | 883 ms | 938 ms | Different measurement from the frozen smoke test. |
| Initial 13 previews | 87.9 ms | 87.1 ms | Bounded viewer behavior was retained. |
| Jump to final page | 137.6 ms | 134.0 ms | Includes the scroll debounce. |
| Frozen GUI peak working set | 76.16 MiB | 81.12 MiB | Increase repeated across runs. |
| GUI peak after scrolling | 91.54 MiB | 96.53 MiB | Similar overhead after navigation. |
| Windows directory | 184,352,240 bytes | 185,589,477 bytes | 235 files in each build. |

Timing ranges overlapped. For example, frozen CLI help ranged from 573 to 1,167 ms before and 566 to 856 ms after. Do not announce a universal speedup. Both versions in this comparison already included preview windowing. The much earlier full-document preview experiment had a different harness and should be kept separate.

**A measurable optimization.** In the logo-only control, the same application code with the previous image took about 105 ms for window construction and initial events versus 135 ms with the supplied 1,254-pixel square image. Peak working set rose from 83.58 to 88.46 MiB. The [window](src/manipdf/gui/main.py#L2029) uses the image for the icon and a 36-pixel sidebar display. Retain the [original artwork](assets/images/ManiPDF_Logo.png). Generate display-sized variants or use a scaled decoder and reuse the resulting pixmap. Check both themes and device scale factors before deciding whether the savings justify more generated assets.

**Potential larger cost.** OCR rasterizes each page at 300 DPI, encodes a pixmap, opens it in Pillow and asks Tesseract to return a PDF page. One A4 RGB raster at approximately 2,480 by 3,508 pixels requires roughly 25 MiB before encoding, image copies, the recognition process or accumulated output. This is a size estimate, not an observed peak. Profile scanned documents before changing resolution. Measure recognition quality and document size alongside elapsed time.

```mermaid
flowchart LR
    Page["Input page"] --> Raster["300 DPI raster"]
    Raster --> Bytes["Encoded image bytes"]
    Bytes --> PIL["Pillow image"]
    PIL --> OCR["Tesseract"]
    OCR --> One["Single-page searchable PDF"]
    One --> Final["Accumulated PDF"]
    Final --> Save["Save output"]
```

**Changes worth measuring next**

1. Split startup cost into imports, PDF initialization, widget construction and first interactive event. The CLI imports operation modules eagerly, including OCR dependencies. Measure help and version with optional engine imports deferred.
2. Measure preview time and memory on text, image-only, mixed-size and rotated pages. Include repeated forward and backward navigation after the first window.
3. Test native engine errors on large files, repeated job cancellation and low-space destinations. Observe peak process memory and whether file handles return to baseline.
4. Track the entire process tree for external tools. The GUI working set cannot explain Tesseract or LibreOffice memory use.
5. Save the benchmark runner, generated fixture recipe, machine metadata, sample counts and results as versioned performance evidence if timing becomes a release criterion. Avoid tight millisecond assertions on shared CI runners.

### 5.5 E5 · Build verification and release operations

The [workflow](.github/workflows/ci.yml) uses a Windows runner, Python 3.12, a pinned uv version, locked dependency sync, read-only repository contents, Ruff, mypy, tests, wheel creation, a PyInstaller build and a frozen test. The Python version floor is broader than the single CI interpreter. A badge points to a workflow. It cannot establish that this commit has passed remotely.

```mermaid
flowchart TD
    Commit["Push or pull request"] --> Sync["Windows locked environment"]
    Sync --> Static["Ruff and mypy"]
    Static --> Source["Unit, integration and source workflows"]
    Source --> Wheel["Build wheel"]
    Wheel --> Bundle["Build native bundle and run smoke checks"]
    Bundle --> Frozen["Frozen pytest case"]
    Frozen -.-> Clean["Proposed clean-machine install and upgrade"]
    Clean -.-> Verify["Proposed provenance and license review"]
    Verify -.-> Release["Proposed signed release and recovery plan"]
```

The highest-value next CI change is to install the built wheel into a clean environment outside the checkout and exercise both launchers, including the logo. A source tree on the import path can hide a missing resource. Test the source distribution as an input to that wheel. For the native artifact, run on a machine without the development environment and confirm that an optional tool can be absent without breaking unrelated operations.

**Release evidence to retain per platform**

- Commit, release version, OS, architecture, Python version, lockfile revision, build tooling and vendor inventory.
- Installer and artifact checksums, signing status, published notices and a record of the actual files distributed.
- Results for fresh install, launch from outside the installation directory, upgrade, uninstall, offline base functions and each advertised optional capability.
- A last-known-good artifact, an owner for withdrawing a faulty release and instructions for preserving user-created PDFs during rollback.

### 5.6 E6 · Local processing, privacy and diagnostics

The application paths reviewed operate on local files. There is no application account workflow or hosted document-processing endpoint in this tree. The vendor script can access the network. External programs, shell history, temporary output, logs and OS facilities remain relevant to a privacy-first claim. This review did not trace network traffic or inspect operating-system policies.

| Surface | Current signal | Suggested control |
| --- | --- | --- |
| CLI inputs | Password prompts exist. Text search and redaction terms can appear in command arguments and output. | Prefer prompts for sensitive values and remove content from routine logs. |
| Worker failures | The runnable prints a traceback and emits a shorter error string. | Give users an actionable error and an optional sanitized diagnostic report. Exercise failures with no attached console. |
| Temporary data | Office conversion uses a unique temporary profile. OCR invokes an external process. | Document temporary storage and verify cleanup after cancellation and failures. |
| Request scope | OCR configuration updates a module-level command and process environment. | Resolve once per worker or pass explicit execution settings. Avoid racing changes across jobs. |
| File integrity | Some outputs are written directly to their final destination. | Test no-overwrite behavior and comprehensive failure cleanup before adding bulk workflows. |
| Support | The README asks for synthetic inputs. | Provide a local diagnostic summary containing versions, platform and capability status with paths omitted by default. |

**Distribution review.** The repository has no top-level license file at the reviewed commit. Neither a public repository nor use of a shared runtime answers the full redistribution question. Record the author's intended terms, verify the actual dependency editions, collect notices and relevant source obligations, and have the release owner review the final package. Keep this separate from technical smoke tests. This is a readiness observation, not a legal opinion.

## 6. Product manager review

### 6.1 Positioning and evidence

**Recommended positioning:** ManiPDF helps people assemble, extract and prepare PDFs locally, then repeat those operations from a terminal when needed. This promise follows from working interfaces and verified file operations. It is narrower than a general-purpose document editor and easier to demonstrate accurately.

The repository shows what the builders intended, which flows work and what is tested. It provides no adoption numbers, support history, interviews, conversion funnel or willingness-to-pay evidence. The following groups are hypotheses for recruiting evaluation participants. They are not measured customer segments.

| Candidate user | Job to be done | What makes the result credible | Likely reason to stop |
| --- | --- | --- | --- |
| Office or operations coordinator | Assemble reports from many folders into one packet. | Each source is identifiable and the final order can be verified. | Two identically named inputs look the same or the wrong file is included. |
| Student, analyst or researcher | Extract sections of long documents and number a handout. | Fast first preview, clear page order and easy reuse of output. | An input such as 8,2 becomes 2,8 without warning. |
| Technical operator | Run predictable commands across a folder of documents. | Stable syntax, nonzero failures, output paths and repeatable results. | A warning exits successfully while producing no output. |
| Person reviewing sensitive material | Remove known text without uploading a document. | Clear match counts, a chance to inspect each result and honest limitations. | An unchanged output is mistaken for a redacted document. |
| Desktop administrator | Deploy one product that serves both office and technical users. | One installation, documented dependencies, predictable removal and upgrade. | Unclear install scope, missing external tools or manual PATH work. |

### 6.2 Journey analysis

#### Journey A · Assemble a packet

A coordinator has `January/report.pdf` and `February/report.pdf`. Both contain only one page. The current viewer shows the same name twice. Even if a mistaken merge is discovered, the list is cleared on apparent success. The user must select the documents again.

**Suggested interaction.** Show enough directory context to tell the reports apart. Support keyboard reordering and retain the list until the result is accepted or a new task begins. Before writing, state the number of inputs and the proposed output. After success, provide an action to show the file in its folder. Start by fixing path identity. The extra controls should follow feedback from a few observed sessions.

#### Journey B · Extract a chapter

A reader previews a document and enters `9,3,9`. They might mean two original pages in source order or a repeated sequence for teaching. Today Extract returns the first interpretation while Sort can produce the second.

**Suggested interaction.** Show a normalized selection summary near the action. Offer an explicit way to preserve the sequence or direct the user to Sort. Keep the existing default while evaluating a change. The cost is one more explanation. The benefit is that users see the effect before producing the wrong handout.

#### Journey C · Process a scan

A user sees OCR and expects it to work. On the reviewed machine the required executable and language data are missing. Today the dependency is resolved during execution. A user may choose files and a destination before learning that the operation cannot run.

**Suggested interaction.** Check the feature when opening the OCR panel, outside the UI thread. Explain which component or language is missing. Offer a recheck and instructions while other tools remain available. If a future installer downloads assets, show source, size, destination and network requirement before asking for consent. Never imply that selecting a local PDF uploads it.

```mermaid
flowchart TD
    Enter["Proposed OCR panel"] --> Check["Check capability in background"]
    Check --> Ready{"Engine and language usable?"}
    Ready -->|"Yes"| Choose["Choose scan and output"]
    Ready -->|"No"| Missing["Explain what is missing"]
    Missing --> Back["Return to other tools"]
    Missing --> Setup["Show setup instructions"]
    Setup --> Check
    Choose --> Execute["Recognize pages and show progress"]
    Execute --> Result{"Output opens and has expected pages?"}
    Result -->|"Yes"| Inspect["Review recognized text"]
    Result -->|"No"| Recover["Keep inputs and offer recovery"]
```

#### Journey D · Automate with the CLI

A script converts every input directory into an output document. If one directory contains no usable images, the current status can imply success to the caller. If the requested filename differs from an Office document's stem, the file may be somewhere other than the caller expects.

**Suggested contract.** Document no-input cases, invalid requests and recoverable tool failures. Ensure the reported output is the one created. For a future machine-readable mode, include a schema version, operation, output paths, affected counts and diagnostic category. Establish the normal exit-code contract first. Adding JSON before that would preserve ambiguity in a second format.

### 6.3 Usability and accessibility opportunities

These are review hypotheses, not findings from a real accessibility study. Offscreen tests cannot establish focus visibility, color contrast on a physical display or assistive-technology behavior.

| Area | Current evidence | What to validate with people |
| --- | --- | --- |
| Discovery | Five panels and 20 tab labels. | Can a first-time user distinguish Split, Extract, Sort, Overlay and Compare without reading code or docs? |
| Feedback | Toast notifications, button text changes and a busy cursor. | Can the user recover after a toast disappears, and can they identify which operation is still running? |
| Validation | Extract changes the input border color. | Is the invalid component described in text and announced to assistive technology? |
| Themes | The desktop initializes in dark mode and exposes a two-way switch. | Check focus, selected states and error colors in both themes. Ask whether remembering the preference is useful. |
| File selection | Desktop accepts drops and opens a picker. | Can all tasks be completed without dragging? Does the picker advertise the accepted formats? |
| Long jobs | Work is generally delegated. No general progress or cancellation protocol was found. | Can a user tell the difference between a slow page, a queued job and a hung external tool? |
| High DPI | The theme switch draws vector-like glyphs and the main logo is scaled. | Examine 100%, 150% and 200% scaling, small laptop screens and long localized labels. |

The first usability changes should reinforce correctness. A clear destination summary, distinct file labels, explicit page order and a persistent result state all reduce the chance of trusting the wrong file.

### 6.4 What to measure before expanding scope

Use consented observation, generated files and local benchmark reports. No background analytics are needed for these questions. Start with a small moderated pilot and report raw counts alongside percentages. Do not capture document contents, passwords, search strings, private file paths or screenshots of personal files.

| Question | Measure | Proposed decision rule |
| --- | --- | --- |
| Can people trust a completed merge? | Compare the ordered source markers with the saved output in every pilot run. | Any silent substitution blocks release of that workflow. |
| Are outputs protected? | Record unintended replacements and partial outputs presented as complete. | Zero unintended replacements in the regression set and pilot. |
| Are page rules understood? | Ask users to predict the result of two selection examples before pressing Save. | Revise the wording if people expect an order different from the preview. |
| Can people recover from missing tools? | Observe whether they identify the missing component and return to a working operation unaided. | Fix the first point where a participant needs outside explanation. |
| Is the CLI dependable? | Compare exit codes and output presence over a fixed success and failure matrix. | Every supported scenario matches a documented outcome. |
| Is navigation responsive? | Time the first visible previews and a distant jump on representative machines. | Establish a baseline by document class before setting targets. |
| Can administrators deploy one package? | Test install, desktop launch, a fresh terminal, upgrade and uninstall. | All steps pass without manual file copying or accidental removal of user files. |

**Pilot design.** Recruit people who normally use the desktop and people who normally automate tasks. Give both groups equivalent synthetic files with obvious page markers. Include a pair of equal basenames, an already populated destination, a scanned page and an unavailable language. Let participants explain what they expect before each irreversible step. Review errors by severity and recovery cost. Small qualitative studies can identify failure modes and confusing labels. They cannot estimate market-wide prevalence.

### 6.5 Product decisions requiring explicit ownership

| Decision | Recommended starting point | Trade-off |
| --- | --- | --- |
| Which workflow anchors the next release? | Merge, Extract, Split and repeatable CLI equivalents. | Focused confidence comes at the cost of postponing broader editing features. |
| How should collisions work? | Preserve existing files and offer a new folder. Explicit replacement is opt-in. | Existing scripts that depend on overwrites may need a flag and migration guidance. |
| What does Compare mean? | Describe current overlay behavior and report unmatched pages. | A true visual change detector is more useful for some reviews but needs independent validation. |
| What does zero-match Redact mean? | Treat it as a distinct review-required result and leave the original intact. | Some automated jobs intentionally allow zero matches. Expose that policy deliberately. |
| Which tools ship by default? | Start with a documented base bundle. Offer additional verified tools when their costs and terms are known. | A smaller download may leave some workflows unavailable offline until prepared. |
| Which platform is first? | Use Windows as the first release candidate because it has local native evidence and a CI definition. | Make macOS and Linux readiness visible separately. |
| Which installation scope? | Choose per-user or machine-wide installation based on the first deployment audience. | Deployment rights, PATH management and servicing differ. Keep one supported scope initially. |

## 7. Delivery plan

### 7.1 Ordered backlog

These are proposals for independently reviewable changes. Effort is relative. **Small** means a contained contract or behavior with targeted tests. **Medium** crosses an adapter and engine or packaging boundary. **Large** requires migration, lifecycle work or verification across environments. The estimates do not imply delivery dates.

| Order | Priority | Work and owner | Size | Completion evidence |
| ---: | --- | --- | --- | --- |
| 1 | P0 | D1 · GUI developer fixes merge identity. | Small | Actual saved PDF contains two distinct source markers in both reorderings. |
| 2 | P0 | D2 and A3 · Core and adapter developers protect folder exports. | Medium | Pre-existing first and last files survive cancelled or rejected writes. All partial results are identified. |
| 3 | P1 | D3 and D4 · CLI and GUI developers align request validation. | Medium | Help examples run successfully. Invalid dimensions, malformed rotations and zero-page requests are rejected before writing. |
| 4 | P1 | D5 · Core developer closes documents on failures. | Small per module | Windows rename succeeds immediately after simulated exceptions with traceback retained. |
| 5 | P1 | A1 · Architect and GUI engineer establish exclusive PDF ownership. | Large | Instrumented tests show no concurrent native calls, no GUI-thread page counting and a clean frozen shutdown. |
| 6 | P1 | D6 · Product and engineering agree on no-op and incomplete-result messages. | Medium | Zero matches, unequal comparisons and failed conversions cannot be mistaken for the intended result. |
| 7 | P1 | E3 and E5 · Build engineer defines and verifies artifact contents. | Medium | A clean machine runs each advertised capability or provides accurate missing-tool instructions. |
| 8 | Decision | Release owner resolves installation scope, distribution rights and support policy. | Cross-team | Recorded decisions, notices and named platform support precede publication. |
| 9 | P1 | Release engineering delivers one tested installer for the selected platform. | Large | Both interfaces work after install and upgrade. Uninstall preserves existing files and unrelated PATH entries. |
| 10 | P2 | D7 and D8 · GUI developers separate responsibilities incrementally. | Medium per area | A moved component retains signal, theme and behavior coverage. No growth in dynamic attributes. |
| 11 | P2 | E4 · Performance engineer reduces measured overhead. | Small per experiment | A controlled comparison shows a worthwhile improvement without visual or functional regression. |

### 7.2 Dependencies and sequencing

```mermaid
flowchart TD
    Tests["Capture regression fixtures"] --> Identity["Correct file identity"]
    Tests --> Safety["Protect destination files"]
    Tests --> Valid["Share validation and results"]
    Valid --> Worker["Control PDF execution and shutdown"]
    Identity --> Pilot["Controlled document workflow pilot"]
    Safety --> Pilot
    Worker --> Pilot
    Scope["Agree on installation scope and shipped tools"] --> Native["Build and verify native package"]
    License["Review rights and notices"] --> Candidate["Release candidate decision"]
    Native --> Candidate
    Pilot --> Candidate
    Candidate --> Monitor["Verify upgrade, uninstall and support process"]
```

The installer work can begin while document handling is being corrected. Publishing it to a broad audience should depend on both tracks. Shipping an installer does not make an ambiguous operation trustworthy. Conversely, waiting for complete three-platform automation would delay useful feedback on the existing Windows build.

### 7.3 Proposed regression specification

Each scenario should check the artifact and the user-facing result. A fixture with uniquely labeled pages makes ordering failures visible even if the page count remains correct.

| ID | Setup and action | Required observation |
| --- | --- | --- |
| R01 | Merge two files with identical basenames and different contents. | Both markers appear once in the selected order. |
| R02 | Reverse the rows and remove the first visible row. | Remaining marker matches the remaining path. |
| R03 | Split into a folder containing the final planned filename. | No file changes until the collision is resolved. |
| R04 | Interrupt an export after the first staged output. | Report incomplete work and preserve every unrelated file. |
| R05 | Select pages 3,1,3 using Sort and Extract. | Documented order and repetition policy verified independently for each tool. |
| R06 | Submit page zero in a one-based selector, a missing angle and invalid grid dimensions. | Actionable errors without tracebacks or destination changes. |
| R07 | Run two different desktop tools while switching documents. | Exclusive PDF execution and correct ownership of every result. |
| R08 | Close the window during a preview or queued export. | Defined shutdown, no orphan worker and no stale update to a destroyed widget. |
| R09 | Search for a term absent from text and present only in an image. | Report no searchable match and avoid a false removal claim. |
| R10 | Compare three pages with one page. | Report the paired count and the two unmatched pages clearly. |
| R11 | Simulate a successful Office process that produces no PDF. | Reject the result even if a stale file already exists at the expected path. |
| R12 | Install the wheel outside the source directory. | Both entry points run and desktop artwork loads with no checkout dependency. |
| R13 | Run the native CLI on a valid input from an unrelated directory. | Expected output reopens and contains the exact selected markers. |
| R14 | Launch with no external tools present. | Core tools work. Optional features explain the missing component without a generic crash. |
| R15 | Install, upgrade and uninstall twice with a pre-existing PATH entry. | No duplicate registration, unrelated settings preserved and one product entry while installed. |
| R16 | Attempt an operation that fails after a document is opened. | The source can be renamed immediately on Windows. |

### 7.4 Release checklist by audience

**For the person processing documents**

- [ ] Input labels uniquely identify files, and the output destination is clear before work begins.
- [ ] A failed or cancelled task preserves existing data and permits a safe retry.
- [ ] Selection order, unmatched pages and zero matches are visible in plain language.
- [ ] Optional capabilities show their requirements without blocking ordinary PDF tasks.

**For the developer or script author**

- [ ] Every documented command example is exercised against generated input.
- [ ] Exit status, output streams, file creation and collision policy agree across source, wheel and frozen program.
- [ ] Every PDF handle has an explicit lifetime, including error paths.
- [ ] Worker ownership is verified during concurrent submissions, rapid navigation and shutdown.

**For the release owner**

- [ ] CI results correspond to the exact tagged commit, with each platform identified separately.
- [ ] The distributed package matches its manifest, version, notices, documented capabilities and installation scope.
- [ ] A clean install, upgrade, offline run and uninstall have recorded results.
- [ ] Release notes identify changes, known limitations, recovery steps and the supported issue-reporting process.

## 8. Evidence and reproduction guide

### 8.1 Reproduce the checks

Start from the reviewed commit in a separate checkout. Use a writable working directory and only synthetic documents. The project targets Python 3.12 or later. For the closest comparison use the recorded interpreter and lockfile. The following commands describe an equivalent Windows validation sequence. Building will replace generated output in the normal distribution folder.

```powershell
$env:PYTHONUTF8 = "1"
$env:QT_QPA_PLATFORM = "offscreen"
uv sync --locked
uv run --locked ruff check .
uv run --locked mypy src/
uv run --locked pytest -q
```

If no native bundle exists the frozen test is skipped. To exercise it on the host platform, run the following in a disposable build checkout.

```powershell
uv run --locked packaging/scripts/build_bundle.py
uv run --locked pytest -q tests/e2e/test_frozen_bundle_e2e.py
```

The review used the existing project environment, a dedicated pytest temporary directory and the already built Windows bundle. It did not build an installer, upload documents or publish a release. The GUI ran offscreen, so this does not establish visual fidelity, screen reader support, OS shell integration or behavior on a different display.

### 8.2 Generate safe example inputs

Run this Python example with the project environment in a fresh directory. Creating a new folder without `exist_ok=True` prevents an accidental second run from replacing a previous fixture. It creates distinct evidence for both the merge and selection cases.

```python
from pathlib import Path

import fitz

root = Path("review-fixtures")
root.mkdir()
for label in ("January", "February"):
    folder = root / label
    folder.mkdir()
    with fitz.open() as pdf:
        page = pdf.new_page()
        page.insert_text((50, 60), label)
        pdf.save(folder / "report.pdf")

with fitz.open() as pdf:
    for number in range(1, 4):
        page = pdf.new_page()
        page.insert_text((50, 60), f"Item {number}")
    pdf.save(root / "sample.pdf")
```

For a visible desktop check, remove the offscreen environment setting in a new terminal before opening the application. Add both reports to Merge and save to a fresh path. Inspect page text, then reverse the order. The automated review used numbered markers and intercepted worker dispatch as described in D1. These month labels make the same mistake easy to identify by eye.

Run the following commands from the directory containing `review-fixtures`, with the project environment activated. The last two are deliberate invalid-input checks. Some are expected to fail on this revision.

```sh
manipdf extract review-fixtures/sample.pdf --pages "3,1,3" -o review-fixtures/extract.pdf
manipdf sort review-fixtures/sample.pdf --order "3,1,3" -o review-fixtures/sort.pdf
manipdf sort review-fixtures/sample.pdf --order "2,0,1" -o review-fixtures/invalid.pdf
manipdf nup review-fixtures/sample.pdf --rows 0 -o review-fixtures/invalid-grid.pdf
```

Compare the page text in each successful output, the error messages, the exit codes and the absence of failed outputs. For an overwrite check use a newly created temporary folder containing only a disposable sentinel named `page_1.pdf`. Do not aim this experiment at an existing document directory.

### 8.3 Traceability index

| Area | Starting points | Review question |
| --- | --- | --- |
| Public contract | [README](README.md), [changelog](docs/CHANGELOG.md), [version](src/manipdf/core/version.py), [metadata](pyproject.toml) | Does the behavior match the documented version, examples and distribution claims? |
| Dispatch | [Root launcher](main.py), [CLI entry](src/manipdf/cli/entrypoint.py), [GUI entry](src/manipdf/gui/entrypoint.py) | Which paths establish Windows identity, stream configuration and freeze support? |
| CLI | [Commands](src/manipdf/cli/main.py), [integration tests](tests/integration/test_cli.py), [entry point tests](tests/integration/test_entrypoints.py) | What is the exact mapping from command syntax to core arguments and exit behavior? |
| GUI | [Main window and panels](src/manipdf/gui/main.py), [theme switch](src/manipdf/gui/widgets/theme_toggle.py), [widget tests](tests/unit/test_gui_widgets.py) | Which state is held by widgets, the running job and the completion handler? |
| Documents | [Organization](src/manipdf/core/organization.py), [utilities](src/manipdf/core/utils.py), [organization tests](tests/unit/test_organization.py) | Are order, bounds, repeats, output identities and document lifetimes explicit? |
| Content changes | [Security](src/manipdf/core/security.py), [modification](src/manipdf/core/modification.py), [security tests](tests/unit/test_security.py), [modification tests](tests/unit/test_modification.py) | Do outputs contain the intended visible changes and honest counts? |
| External programs | [Conversions](src/manipdf/core/conversions.py), [advanced operations](src/manipdf/core/advanced.py), [runtime](src/manipdf/core/runtime.py), [runtime tests](tests/unit/test_runtime.py) | Which operations genuinely ran with external executables, and which used substitutes? |
| Distribution | [Spec](packaging/manipdf.spec), [runner](packaging/scripts/build_bundle.py), [vendor staging](packaging/scripts/fetch_vendors.py), [packaging tests](tests/integration/test_packaging_config.py) | Which dependencies, resources and launchers reach the final artifact? |
| Plans | [Roadmap](docs/plans/DISTRIBUTION_PHASES_PLAN.md), [Phase 3 blueprint](docs/plans/PHASE-3-INSTALLER-IMPLEMENTATION-PLAN.md), [release checklist](docs/plans/checklist.md) | Which items are plans, which are implemented and which are independently verified? |
| Automation | [Workflow](.github/workflows/ci.yml), [frozen test](tests/e2e/test_frozen_bundle_e2e.py), [build guide](docs/plans/pyinstaller-spec.md) | Does the evidence apply to the exact artifact being published? |
| Contributor guidance | [Feature workflow](.agents/skills/feature-workflow/SKILL.md), [maintainer guide](.agents/skills/manipdf-maintainer/SKILL.md), [alternate workflow](.opencode/skills/feature-workflow/SKILL.md) | Are contributors working from consistent instructions? |

### 8.4 Documentation and maintenance findings

- The original Phase 3 blueprint describes a baseline before runtime discovery was available. Preserve it as decision history, label its assumptions and link readers to the current [build instructions](docs/plans/pyinstaller-spec.md). Reintroducing a second path resolver would duplicate existing behavior.
- The [plans index](docs/plans/README.md) describes a fixed LibreOffice command name. The engine delegates to the resolver, which checks both names and platform locations. Derive installation examples from the actual resolver.
- The [release checklist](docs/plans/checklist.md) and the platform plans differ on installer script placement. Keep authored packaging recipes in tracked source directories and reserve ignored build output for generated files.
- The [changelog](docs/CHANGELOG.md) records historical test counts and a prior feature set under 0.2.1. Use an unreleased section for changes since that release. Historical test counts should stay historical.
- The alternate repository workflow under `.opencode` still mentions SmartBackup. The `.agents` workflow describes ManiPDF. Use a single maintained guide or a generated mirror and check both after updates.
- Technical review documents age quickly. Update the release checklist and product documentation when behavior changes. Preserve this report as an assessment of the named commit, with a later follow-up recording which findings were fixed.

### 8.5 Limits and unresolved questions

No customer research, market analysis or production analytics were supplied. No behavior was inferred from a live GitHub Actions badge. No actual Office engine, Tesseract language pack, browser runtime, macOS application, Linux package or installer was verified during this review. The performance evidence concerns a small synthetic text workload. A large scan, a damaged PDF, a complex form, an encrypted document and a network drive can behave differently.

The review examined source behavior and functional correctness. It was not a penetration test, a forensic sanitization assessment, a licensing clearance or an accessibility certification. The proposed tests should be run on representative data and supported platforms before stronger claims are made.

**Most useful next change:** add a failing same-basename Merge test, bind each list entry to its actual path and verify the resulting page contents in both orders. This is a small change with a clear user benefit and an unambiguous completion test.

