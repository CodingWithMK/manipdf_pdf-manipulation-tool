# ManiPDF performance after the rotation fix

The optimized version uses PDFium for simple page imports and rotation, reuses drawing resources and encodes masked images directly. It keeps the migrated dependency set. The GUI loads preview support at startup. Other tool imports run on demand.

## Core operations

Medians in milliseconds. A ratio below one means the optimized version took less time than PyMuPDF. The first four columns describe this run only.

| Measure | PyMuPDF | Migration | Optimized | Change vs migration | Ratio vs PyMuPDF |
|---|---:|---:|---:|---:|---:|
| Page count | 2.30 | 1.80 | 1.81 | +0.4% | 0.79x |
| 12 previews | 28.79 | 31.21 | 30.71 | -1.6% | 1.07x |
| Extract 100 pages | 32.99 | 321.98 | 46.43 | -85.6% | 1.41x |
| Rotate one page | 28.65 | 469.88 | 54.81 | -88.3% | 1.91x |
| Merge 200 + 200 | 82.29 | 778.99 | 93.86 | -88.0% | 1.14x |
| Compress | 55.86 | 382.93 | 312.93 | -18.3% | 5.60x |
| Number 200 pages | 231.78 | 1,169.58 | 809.00 | -30.8% | 3.49x |
| AES-256 encryption | 50.03 | 607.90 | 549.73 | -9.6% | 10.99x |
| Render 3 pages at 144 dpi | 225.58 | 147.45 | 143.48 | -2.7% | 0.64x |
| Redact 9 matches | 23.51 | 1,474.63 | 729.62 | -50.5% | 31.03x |
| Replace 9 matches | 42.28 | 1,466.21 | 719.71 | -50.9% | 17.02x |

## Desktop

Qt offscreen, fresh processes. Startup ends at the first event processing. The first window has 13 thumbnails. The scroll test includes debounce. Peak working set is in MiB.

| Measure | PyMuPDF | Migration | Optimized | Change vs migration | Ratio vs PyMuPDF |
|---|---:|---:|---:|---:|---:|
| Startup ms | 1,039.32 | 1,552.31 | 1,166.06 | -24.9% | 1.12x |
| First previews ms | 89.52 | 116.10 | 118.03 | +1.7% | 1.32x |
| Jump to end ms | 124.31 | 139.04 | 134.28 | -3.4% | 1.08x |
| Peak after scrolling MiB | 100.27 | 104.94 | 84.57 | -19.4% | 0.84x |

## Frozen Windows smoke tests

Only the optimized shared bundle was rebuilt and measured in this comparison. The old frozen measurements in the [migration report](PDF_ENGINE_BENCHMARK.md) were recorded under different conditions. Do not infer a speedup from those numbers.

| Command | Median ms | Range ms | Peak MiB |
|---|---:|---:|---:|
| help | 679.0 | 576.0 to 701.5 | 32.6 |
| extract | 959.9 | 775.8 to 1055.9 | 50.0 |
| gui | 1059.0 | 1007.2 to 1331.5 | 67.5 |

## Output bytes

| Operation | PyMuPDF | Migration | Optimized |
|---|---:|---:|---:|
| Extract 100 pages | 110,025 | 57,581 | 59,576 |
| Rotate one page | 110,858 | 115,067 | 118,779 |
| Merge 200 + 200 | 223,165 | 231,601 | 239,121 |
| Compress | 70,543 | 86,786 | 86,786 |
| Number 200 pages | 149,920 | 237,619 | 214,550 |
| AES-256 encryption | 120,454 | 124,755 | 124,755 |
| Redact 9 matches | 7,222 | 163,269 | 70,307 |
| Replace 9 matches | 8,022 | 158,633 | 67,692 |

## Timing spread in milliseconds

| Operation | PyMuPDF | Migration | Optimized |
|---|---:|---:|---:|
| Page count | 1.5 to 2.6 | 1.7 to 1.9 | 1.8 to 2.0 |
| 12 previews | 26.9 to 29.9 | 26.8 to 33.9 | 28.4 to 34.5 |
| Extract 100 pages | 31.5 to 36.4 | 248.9 to 414.1 | 41.9 to 70.2 |
| Rotate one page | 27.8 to 30.6 | 396.9 to 948.2 | 50.0 to 56.0 |
| Merge 200 + 200 | 64.8 to 90.1 | 663.1 to 869.6 | 85.5 to 120.1 |
| Compress | 42.7 to 80.5 | 328.7 to 447.9 | 249.6 to 345.9 |
| Number 200 pages | 209.9 to 439.1 | 1137.3 to 1425.6 | 697.3 to 1071.8 |
| AES-256 encryption | 38.0 to 54.7 | 321.6 to 683.3 | 351.1 to 643.9 |
| Render 3 pages at 144 dpi | 204.8 to 238.7 | 128.7 to 158.4 | 136.4 to 155.3 |
| Redact 9 matches | 14.8 to 72.9 | 1343.1 to 2049.3 | 665.3 to 940.4 |
| Replace 9 matches | 31.6 to 61.1 | 1260.8 to 1666.7 | 627.3 to 1178.4 |
| ready_ms | 970.6 to 1135.1 | 1512.6 to 2187.2 | 1001.7 to 1247.2 |
| preview_ms | 80.9 to 105.2 | 105.9 to 198.7 | 110.9 to 160.7 |
| jump_ms | 114.4 to 140.1 | 114.2 to 152.8 | 110.4 to 136.1 |

## How to interpret these results

- Windows, Python 3.12.16. PyMuPDF 1.27.2.2 at c0855ae, migration at 257a9c3 and the optimized working tree on perf/pdf-engine-and-rotated-redaction. The same Phase 3 text fixture was used in every run. Rendering and edits use the first three pages.
- One warm-up and seven measured samples per version. Each version runs in its own process. Only one timed operation runs at a time, rotating the starting version. Core timers exclude imports and validation. The raw CPU clock has limited resolution. Core peak working set accumulates across cases.
- The desktop and frozen tests were repeated after moving preview imports out of the first interaction. Core code did not change. See [runner instructions](../benchmarks/README.md) and [raw samples](PDF_ENGINE_OPTIMIZED_SAMPLES.json).
- Treat small differences in unchanged code such as encryption and compression as noise. Simple text pages do not predict performance on books with complex fonts, large scans, forms or images. No vendor payloads were staged.
- The redaction tests check visible masks, extraction and subsequent searches on rotated and numbered pages. Rebuilding an edited page still flattens content and uses an approximate text layer. This does not sanitize metadata, recover text from scans or guarantee safe treatment of complex layouts.
- CI discovers the new regression cases through the existing test jobs. No timing thresholds are enforced. Preview caching was left out because the measured repeat-window cost did not establish a need to retain document pixels.
