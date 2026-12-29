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
Page reconstruction remains raster-based at 300 DPI. It does not preserve the
original typeface or the accessibility structure of a rebuilt page.

## Operation semantics

- Overlay repeats the first stamp at 35% opacity. Use the GUI percentage or
  CLI `--opacity 1` for full strength.
- Compare blends corresponding pages at 50% through the shorter document.
  It is a visual comparison, without automated change annotations.
- Watermark defaults to a diagonal with multiply blending. Select diagonal, top, center or bottom in the GUI
  or use `--position`, `--size`, `--angle` and `--opacity` on the CLI.
  Size is a maximum. Check for collisions with existing headers or footers.
- REVIEW remains a human checkpoint even when automated checks pass.

## Open findings from the 20-page review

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
