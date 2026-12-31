# Maintaining performance without losing document fidelity

Use this guide for changes to PDF operations, previews, imports, workers and
packaging. Start with the user action and the output that must survive it.

## Choose where to optimize

| Change | Preserve | Measure |
|---|---|---|
| Opening the app | CLI stays Qt-free. Load optional tools on demand. Keep expensive imports off the first interactive callback. | Fresh launch, first preview, first tool use and peak working set. |
| Scrolling or switching documents | Bound the preview window. Reject late results from the previous document. Restore controls on errors. | First, middle and last windows, rapid jumps, image identity and retained memory. |
| Page operations | Keep native eligibility checks in the core. Use pypdf when the fast path cannot preserve required structures. | Page count, order, duplicates, rotation, crop boxes, links, bookmarks, forms, annotations and metadata. |
| Numbering and watermarks | Batch drawing and parsing. Reuse only identical overlays with the same geometry, orientation and content. | Time and output size on mixed page sizes, repeated stamps and unique numbers. |
| Editing and redaction | Preserve rotation, color, visible coverage and nearby words. Keep a searchable layer aligned with the rendered page. | Match count, pixel coverage, repeat searches, file size and peak memory. |

### Lessons from the migration

- The [three-way comparison](../../../../docs/PDF_ENGINE_OPTIMIZED.md) measured
  about 88% less time for rotation and merging on simple text files after using
  PDFium. Test both the fast path and fallback. Do not use speed as evidence of
  structural equivalence. Decide eligibility before writing the destination.
- Deferring preview imports once raised first-preview latency to about 407 ms.
  Loading preview support at startup brought it back to about 118 ms. Check
  the complete interaction when shifting costs between startup and first use.
- Keep PDF processing in core and Qt updates on the GUI thread. Use the shared
  PDFium lock for every native call and destruction, including new documents.
  Close pages, text handles and bitmaps promptly. Avoid passing live handles
  between workers. A thread pool does not make PDFium calls thread-safe.
- Process one page or bounded window at a time where possible. Avoid repeated
  whole-document parsing and redundant pixel copies. Use grayscale only after
  verifying every pixel is neutral. Measure before caching. Bound caches by
  memory, invalidate on source or rendering changes and clear sensitive data
  when the document closes. Do not persist user pages for benchmark reuse.

## Redaction release checks

1. Test direct redaction and replacement followed by redaction at 0, 90, 180
   and 270 degrees, with and without numbering. Check page rotation separately
   from the direction of text drawn inside the page.
2. Reopen the saved PDF. Verify expected matches, removal from extracted text,
   opaque pixels across the target, legible surrounding content and repeat
   searches. Check that the original unmasked page cannot be recovered from
   an underlying image or stream. A visual overlay alone is insufficient.
3. On zero matches, raise a core error before writing. Expect a GUI error,
   nonzero CLI status and unchanged destination, including an existing file.
   Do not log sensitive search terms or report success.
4. Document limitations. Rebuilt pages flatten content. The approximate search
   layer cannot guarantee correct treatment of scans, complex scripts or all
   layouts. Text redaction does not sanitize an entire document.

## Produce evidence for review

- Add deterministic regression cases under the appropriate test tier. Check
  failures, resource cleanup and repeated requests. Keep timing assertions
  out of shared CI unless a stable runner and agreed budget exist.
- Follow the [Windows benchmark instructions](../../../../benchmarks/README.md).
  Compare one change at a time on the same machine, inputs and dependency
  versions. Record revisions, Python, OS, input hashes and vendor status.
  Adapt the snapshot paths for future revisions and label the results clearly.
- Run sequentially, rotate version order, discard warm-up and retain at least
  seven samples per case for the standard comparison. Validate outputs outside
  the timer. Report median and range, CPU, peak memory and output bytes.
  Distinguish steady-state core calls from fresh processes and frozen launch.
- Include representative scans, color pages or complex documents when the
  change affects them. Use synthetic or authorized fixtures. Keep PDFs and
  build artifacts out of Git. Inspect raw samples for private data before sharing.
- Report correctness failures first, then improvements, regressions and limits
  of the evidence. Treat small changes with overlapping ranges cautiously.
  Do not claim gains in unchanged paths or compare historical frozen times
  with fresh results as if they were paired. Record any skipped checks.
