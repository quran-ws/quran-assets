# Vector quality review

The review is reproducible and uses the SVGs actually delivered to consumers. Install
`requirements.txt`; Cairo and Poppler must also be available. On Apple Silicon Homebrew,
set `DYLD_FALLBACK_LIBRARY_PATH=/opt/homebrew/lib` when running CairoSVG.

```sh
python -m qa quality --out work/quality
python -m qa quality --baseline tests/quality-baseline.json --out work/quality
python -m pytest -q
```

The report covers 360px and 1000px full renders, plus a 1000px top-left crop from a
4000px render. Each comparison sheet puts `clean.png` above the SVG. `fills.png`
hides linework so the underlying fills can be inspected independently.

Metrics:

- Ink IoU: dark/saturated pixel overlap, excluding the transparent slot. The cleaned
  scan is resized to the SVG canvas. This does not undo intentional symmetry or
  deskewing; compare changes against the same asset, not scores between designs.
- Palette distance: mean marginal Wasserstein distance between fixed 8-bit Lab
  histograms, normalized to 0–1. Fixed bins permit comparison when the palette changes.
  Per-group area deltas are also recorded as diagnostics against that run's palette.
- Uncovered line fraction: transparent fill beneath internal strokes at 1000px. Two fills
  that meet under the middle of a line cover three quarters of its pixels there, which counts
  as covered.
  Slot boundaries and exterior edges are excluded by one stroke width because they
  intentionally border transparency. The eligible pixel count is recorded too.
- Open and isolated endpoints: measured in the shared path coordinates, before
  mirroring. Closed subpaths are excluded. An isolated endpoint can be a legitimate
  floral tip or meet another path's interior, so this is a diagnostic, not a zero-end
  requirement or a connectivity proof. Inspect the rendered linework too.

The default gate fails for a missing asset/size or a deterioration greater than
0.02 in ink IoU, palette distance, or internal fill coverage. The numbers do not
replace visual inspection. A source-limited design must remain identified as such;
an improved average cannot excuse a broken individual asset.

The initial committed assets are backed up locally in `work/baseline/assets`; their
measurements are in `work/baseline-quality-v2`. The original handover's visual ratings
were provisional: enlarged review exposed broken marker outlines and detached scan
marks that were not evident at app size.

## Drawn assets

A page frame is a drawing of the repeating ornament (METHOD §7), so its score is not that of a
trace. The overlay against one printed page contains the errors of that page: the press puts the
colours of the Susi page about 2 px beside its black lines, and `ink_iou` stays near 0.54 although
the same drawing scores 0.86 on the Duri page. Compare a frame with its own baseline only, and
look at the sheets.

| frame | ink IoU at 1000 px, trace | drawing |
|---|---|---|
| mushaf-douri | 0.74 | 0.86 |
| mushaf-hafs-adi | 0.60 | 0.88 |
| mushaf-hafs-madinah-kabir | 0.66 | 0.87 |
| mushaf-hafs-madinah-mumtaza | 0.81 | 0.83 |
| mushaf-hafs-madinah-mumtaza-1414 | — | 0.83 |
| mushaf-qalon | 0.76 | 0.88 |
| mushaf-shubah | 0.76 | 0.73 |
| mushaf-sousi | 0.72 | 0.55 |
| mushaf-warsh | 0.68 | 0.82 |

The margin frames, and the two other drawings of the 1414 mushaf:

| asset | ink IoU at 1000 px |
|---|---|
| margin-frames/mushaf-douri | 0.84 |
| margin-frames/mushaf-hafs-adi | 0.87 |
| margin-frames/mushaf-hafs-madinah-kabir | 0.88 |
| margin-frames/mushaf-hafs-madinah-mumtaza | 0.91 |
| margin-frames/mushaf-hafs-madinah-mumtaza-1414 | 0.89 |
| margin-frames/mushaf-qalon | 0.91 |
| margin-frames/mushaf-shubah | 0.87 |
| margin-frames/mushaf-sousi | 0.87 |
| margin-frames/mushaf-warsh | 0.78 |
| surah-headers/mushaf-hafs-madinah-mumtaza-1414 | 0.87 |
| ayah-markers/mushaf-hafs-madinah-mumtaza-1414 | 0.75 |

These ornaments are open at some places, so more of their lines stand between a fill and bare
paper. Such a line counts as uncovered. The 1414 margin frame has the most of them (0.41), because
the place for its words has no tint.

`tests/test_drawings.py` checks every drawn asset: the committed files come from the pieces, and no
line crosses the free place. `tests/test_margin_frames.py` checks that the pieces of a margin frame
meet, and that the words of its print fit in. `tests/test_frames.py` holds the geometry of a border: the pieces meet at the same depth with the same pen,
the border fills a box of any shape without stretching, the blank strip stays under 3.2 % of the
short side, and each label place is optional. `tests/test_frame_js.py` checks that `frame.js`
gives the same layout and the same pixels as the Python code.
