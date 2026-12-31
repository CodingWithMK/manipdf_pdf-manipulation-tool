# Visual fidelity and benchmark plan

## Acceptance criteria

1. Retain the original PDF and record its hash. Use the same two pages,
   suites and mode as the baseline. Keep reports and screenshots private.
2. Rebuild affected pages only. Isolate the invisible PDF text state, preserve
   word separators, use a Unicode font and position replacements at the source
   baseline. Check visible pixels and extracted text separately.
3. Validate direct and chained masks against the original text bounds, including
   0, 90, 180 and 270 degrees. Inspect both edges in the embedded 300 DPI image.
   A successful sample cannot certify safe redaction on arbitrary PDFs.
4. Preserve first-page stamp and pairwise comparison semantics. Composite
   a transparency group once per stamp, reuse the shared stamp and verify that
   opaque backgrounds leave the base visible. Keep vector content.
5. Fit the default diagonal watermark across the page. Bound rotated text against
   page dimensions. Provide explicit placement and opacity controls.
6. Load a known font for offscreen captures only. Check both GUI themes.
7. Run unit, integration and end-to-end tests, lint and static analysis. Compare
   adapter time separately from validation. Use repeated benchmark samples
   before claiming speedups.

## Runtime and licensing

Reuse ReportLab's Bitstream Vera and its license in the one-directory runtime.
ManiPDF source remains MIT. No new library, Qt module or external font download
is required. Vera covers the tested Turkish text, with limited script coverage.
Fallback page reconstruction remains raster-based at 300 DPI. It does not preserve the
original typeface or the accessibility structure of a rebuilt page.

## Operation semantics

- Overlay repeats the first stamp at 35% opacity. Use the GUI percentage or
  CLI `--opacity 1` for full strength. Match pages with `--pairwise` to avoid
  repeating a cover on later pages. Unpaired base pages are retained.
- Compare adds a red mask over the first document through the shorter length.
  Only the base text is searchable. Inspect subtle changes at full resolution.
- Watermark defaults to a diagonal with multiply blending. Select diagonal, top, center or bottom in the GUI
  or use `--position`, `--size`, `--angle` and `--opacity` on the CLI.
  Size is a maximum. Check for collisions with existing headers or footers.
- REVIEW remains a human checkpoint even when automated checks pass.

## Original findings from the 20-page review

- Restore inline extraction order on pages 1 and 3, including after rotation
  and redaction. Compare the full author line and bibliography entry with the
  expected replacement in place. Match the original font metrics and weight
  when permitted and preserve vector content where safe.
- Detect occupied footer space before numbering. Check the caption on page 6,
  dense text on pages 7 and 11, and spacing on pages 8, 12, 13 and 20.
- Make repeated versus corresponding stamps explicit in the preview.
  Evaluate difference highlighting and avoid duplicate searchable text in
  Compare. Check that Overlay does not unintentionally repeat title metadata.
- Consider optional deduplication for image extraction. The 115 source objects
  represented 20 distinct images. Preserve every occurrence by default.


## Implementation and verification

Work through these checks in order. Use the original 20-page selection and
keep its hash, private reports and any screenshots outside version control.

1. **Numbering.** Measure the formatted string and sample a grayscale footer
   strip at 2 pixels per point. Test center, right and left at two heights.
   Reject any candidate with pixels below 235 or outside the visible page.
   If none fits, report the page before writing. Check the changed pixel bounds
   at 3 pixels per point on all pages, including rotated and cropped fixtures.
   Light artwork can still fall below the detector's sensitivity.
2. **Reading order.** Paint the masked background first. Write the searchable
   words and visible replacements in a single text object, restoring text
   state between runs. Check punctuation and full token sequences in pypdf
   and PDFium after each rotation and chained redaction. Normalize PDFium
   orientation before extraction since it can reorder upside-down source text.
3. **Vector edits.** For simple WinAnsi runs starting with the search term,
   sum declared widths and subtract kerning adjustments. Scale only the
   replacement horizontally and restore the original advance before the suffix.
   Require positive known widths, an unembedded font and a matching count.
   Unsupported edits use the reconstruction path. Redaction always uses
   reconstruction on affected pages. Check unchanged pixels beyond the two
   author names and verify original font sizes and weights.
4. **Overlay.** Confirm the GUI mapping description changes with the selection.
   Check that corresponding stamps appear only on their own pages. Preserve
   extra base pages. The repeated mode intentionally includes stamp text.
5. **Compare.** Fit the second rendering to the first. Check the largest RGB
   channel difference at up to 2 pixels per point, capped at 1800 pixels on
   the long side. Mark differences above 12 with translucent red. Compare
   identical pages, a two-name edit and unequal inputs. This is visual
   comparison only. Alignment changes can highlight large areas.
6. **Extraction.** Hash RGBA bytes plus dimensions only in unique mode.
   Retain the first original encoded file per match. Check 115 occurrences
   and 20 distinct images with the local sample.

## Local performance checks

Three calls per operation on the same 20 pages, measured in a fresh Python
process per operation and revision. Baseline was 7a83211. CPU times are medians
in seconds. Peak working set in MiB covers the process, including imports.
Other tests ran concurrently, so these are local observations, not release
thresholds. The edited name was present on two pages. Overlay and Compare used
the same watermarked document.

| Operation | Baseline CPU | Revised CPU | Baseline peak | Revised peak |
| --- | ---: | ---: | ---: | ---: |
| Edit text | 4.20 | 2.38 | 161 | 76 |
| Number | 2.33 | 2.52 | 68 | 78 |
| Repeat first stamp | 2.44 | 2.34 | 76 | 76 |
| Compare | 4.33 | 12.31 | 71 | 133 |

Compare now renders both pages. A one-bit stencil reduced the first highlight
implementation from 16.66 CPU seconds and 142 MiB. The older blend performed
less work but duplicated text and did not locate changes. The comparison file
fell from 4.61 MB to 2.50 MB. No additional runtime dependencies were added.
