# ManiPDF PDF engine migration benchmark

**Release recommendation: hold.** Editing a rotated page can prevent later redaction from finding visible text. The previous engine found the target in all eight cases.

## Reproduce the redaction regression

1. Create a 240 x 100 point PDF in ReportLab. Draw "Sample Rust. Replace" at (10, 60) in 12 point Helvetica.
2. Rotate the page using ManiPDF. Test 0, 90, 180 and 270 degrees separately.
3. On each rotated original, redact "Rust". The new engine found one match in every case. The sampled interior of each mask was solid black.
4. Repeat from each rotated original, first replacing "Replace" with "New" and saving. Then redact "Rust" in the edited file.
5. At zero degrees, one match was masked. At 90, 180 and 270 degrees, the new engine reported zero matches and retained the target. The original PyMuPDF implementation found one match at each angle with and without editing.

The rebuilt search layer in src/manipdf/core/text_edits.py positions individual glyphs without restoring the original writing direction. This is a likely cause. Preserve orientation and require both pixel and text checks for each angle before release. Do not rely on text extraction alone.

## Method

Compared commit c0855ae with PyMuPDF 1.27.2.2 against the migrated working tree on Windows, Python 3.12.16. The old source and engine were isolated under build/oldperf. A single warm-up was discarded. Values are medians with observed minimum and maximum. Lower times are better.

The machine was substantially slower than during Phase 3. GUI and core jobs overlapped for part of the run. Use the paired comparisons and CPU evidence for direction, not the absolute wall times as deployment targets. CPU clocks have coarse resolution. The historical frozen measurements were collected separately and cannot isolate the migration effect.

## Core operations

Seven timings per implementation in alternating order in one Python process, excluding imports, garbage collection and validation. Input was the same 200-page text fixture used for Phase 3. Extract selects the first 100 pages. Rotation changes the first page. Merge combines two copies. Preview requests 12 pages starting at index 94. Render uses three pages at 144 dpi. Edit and redact use three pages with nine matches. File sizes are final output bytes.

| Operation | Old ms (range) | New ms (range) | New / old | CPU ms old / new | Bytes old / new |
|---|---:|---:|---:|---:|---:|
| count | 4.8 (2.6 to 41.5) | 9.3 (2.1 to 53.8) | 1.93x | 0.0 / 0.0 | - |
| preview | 155.5 (118.7 to 214.4) | 168.5 (121.6 to 315.1) | 1.08x | 62.5 / 62.5 | - |
| extract | 170.7 (126.0 to 237.0) | 1,133.0 (910.3 to 1,527.1) | 6.64x | 78.1 / 593.8 | 110,025 / 57,581 |
| rotate | 129.9 (106.0 to 404.7) | 1,895.5 (1,575.0 to 2,425.9) | 14.59x | 78.1 / 953.1 | 110,858 / 115,067 |
| merge | 814.5 (546.4 to 1,171.0) | 4,093.0 (3,612.8 to 4,291.2) | 5.03x | 328.1 / 2187.5 | 223,165 / 231,601 |
| compress | 354.1 (242.9 to 588.4) | 2,168.0 (1,530.5 to 4,903.2) | 6.12x | 218.8 / 1062.5 | 70,543 / 86,786 |
| numbers | 1,570.5 (1,053.3 to 2,612.8) | 6,548.1 (5,241.4 to 8,229.0) | 4.17x | 1015.6 / 4203.1 | 149,920 / 237,619 |
| encrypt | 154.4 (115.6 to 498.0) | 1,527.7 (1,131.2 to 2,577.1) | 9.89x | 140.6 / 1000.0 | 120,454 / 124,755 |
| render | 640.1 (523.6 to 695.7) | 381.1 (315.7 to 437.9) | 0.60x | 406.2 / 281.2 | - |
| redact | 35.2 (30.9 to 51.6) | 3,029.6 (2,867.5 to 3,231.2) | 86.03x | 31.2 / 2796.9 | 7,222 / 163,269 |
| edit | 82.1 (75.2 to 98.4) | 2,973.4 (2,906.9 to 3,033.1) | 36.21x | 78.1 / 2781.2 | 8,022 / 158,633 |

## Source GUI

Seven fresh processes per version after warm-up in alternating order. Qt ran offscreen. Startup ends at first event processing. The Extract worker created 13 previews. Jump includes the 80 ms debounce. Memory is peak working set.

| Measure | Historical Phase 3 | Old rerun (range) | New rerun (range) |
|---|---:|---:|---:|
| ready_ms | 938.03 | 8,094.6 (7,407.5 to 12,740.0) | 16,862.5 (11,561.9 to 22,362.3) |
| preview_ms | 87.13 | 563.2 (359.7 to 1,315.6) | 942.0 (555.8 to 2,025.8) |
| jump_ms | 133.95 | 329.4 (246.8 to 401.5) | 303.4 (261.7 to 390.6) |
| Peak MiB | 96.53 | 98.0 (97.8 to 98.3) | 104.4 (104.0 to 104.4) |

## Frozen Windows bundle

The old release figures come from the archived Phase 3 report. The new figures use the same commands with a clean onedir build. Extraction includes startup, saving 100 pages and exit. The GUI test includes shutdown. Neither build includes vendor payloads.

| Measure | Historical Phase 3 | Migrated rerun (range) |
|---|---:|---:|
| help_ms | 670.43 | 4,180.7 (2,339.3 to 7,600.8) |
| extract_ms | 583.99 | 4,801.4 (2,481.4 to 8,896.6) |
| gui_ms | 851.82 | 6,266.9 (2,973.5 to 8,789.6) |
| help peak MiB | 54.96 | 55.2 (55.0 to 55.2) |
| extract peak MiB | 53.42 | 54.4 (54.3 to 54.7) |
| gui peak MiB | 81.12 | 82.5 (82.4 to 82.9) |

## Stability and scope

Thirty preview requests from four threads covered the beginning, middle and end. All 360 PNGs verified and each window produced consistent hashes. PDFium access is serialized. This checks repeatability, not parallel throughput or long-term memory leaks.

Core checks included page counts, extraction endpoint text, rotation, password acceptance, PNG integrity, match counts and text removal. These checks do not establish visual fidelity for every page. Scans, complex scripts, forms, OCR, office conversion and native installer behavior remain outside this run.

Prioritize rotated redaction correctness, then profile pypdf page cloning and repeated overlay creation. Compare representative scanned and mixed-content PDFs before deciding on a replacement backend.
