# SVG conventions

Surah headers, page frames, margin frames and ayah markers share one contract, so an app can
treat them uniformly. The labels around the text (running heads, page numbers, margin marks) are small
files with an index of their own. [Page labels](#page-labels) describes them.

## Naming — `<lineage>-<name>`

Every style id is the lineage, a hyphen, and the lineage's own name for the thing:

| | |
|---|---|
| scan-derived (mushaf PDFs) | `mushaf-qalon`, `mushaf-hafs-madinah-kabir` |
| font-derived (OFL fonts) | `font-003-regular`, `font-010-regular-bold` |

One rule, no exceptions, applied to every type — so a mushaf's header, frames and marker still
share a style id (`surah-headers/mushaf-qalon`, `page-frames/mushaf-qalon`,
`margin-frames/mushaf-qalon`, `ayah-markers/mushaf-qalon`), while the 47 font-derived markers
sit in the same `assets/ayah-markers/` directory without a second naming vocabulary growing
beside the first.
`qa.style_id` / `qa.split_style` mint and parse it; `catalog.json → lineage` is derived from
the prefix, never written by hand.

The bare names stay bare where they are not asset ids: `sources/mushafs.json` and
`qa/jobs/<type>.json` describe mushafs, not assets, and key on `qalon`.

## File set per asset (`assets/<type>/<style>/`)

| file | what |
|---|---|
| `color.svg` | full-colour, recolourable by group |
| `mono.svg` | one-colour silhouette, `currentColor` |
| `line.svg` | linework only, constant-width strokes, `currentColor` |
| `meta.json` | palette, slot, viewBox, stroke widths, symmetry, provenance, detection boxes |
| `source.png` / `source.jpg` | the raw crop from the scan (title / text / number included); absent when the scan is not published |
| `clean.png` / `clean.jpg` | the cleaned crop that was traced, or that the drawing is compared with; absent when the scan is not published |
| `slices/` | drawn assets only: the pieces that the files above are built from |

Not every asset has every file, so read `catalog.json → variants` rather than assuming three.
A font-derived marker ships `color.svg`, `mono.svg`, `meta.json` and `source.svg` (the extracted
glyph outline, its provenance crop): it has no constant-width linework, so no `line.svg`, and no
scan, so no `clean.png`.

## Root element

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 <w> 100"
     data-style="mushaf-qalon" data-lineage="scan" data-mushaf="qalon"
     data-asset="surah-header" data-variant="color"
     data-symmetry="4" data-slot="181.9 8.6 504.3 83.6"
     data-source-file="qalon.pdf" data-source-page="607" data-source-box="341 300 1348 416"
     data-source-url="…">
  <metadata>{ …JSON provenance: mushaf, riwayah, file, sha256, url, archive_item, archive_url,
              pdf_page, crop_box_px, occurrence, occurrences_on_page, pipeline, extracted… }</metadata>
```

* **data-style** is the style id and **data-lineage** is `scan` or `font` — the two attributes
  every asset carries, whatever it was made from. **data-mushaf** is the bare mushaf id and is
  present on scan assets only: a font-derived asset has no mushaf. Select on `data-style` unless
  you specifically mean a mushaf.
* **viewBox** is normalised to height 100; width = 100 × aspect. No `width`/`height` attributes —
  size it with CSS. An ayah marker has a blank edge in its box: 10 to 17 units on each side in the
  markers of the mushafs, so one height gives them all about the same size, and about 5 units in the
  font markers.
* **data-slot** = `x y w h` in viewBox units: the empty area the app fills (surah name / page text /
  words of a margin mark / ayah number). `catalog.json` also gives `cx, cy`.
* **data-symmetry**: `4` (quadrant mirrored both ways), `2` (left/right), `c2` (180° rotation),
  `1` (whole, no mirroring; every drawn asset). Mirrored files have
  `<defs><g id="q-<style>-<asset>-<variant>">…</g></defs>` + `<use>` elements. The id is unique per file, so any number of assets can be inlined into one
  document without their `<use>` references crossing — the sprite sheet still namespaces it again.
* Paths use absolute `M/C/L/Z` (after svgo: relative + `h/v` too) — no transforms except the one
  `scale()` on the quadrant group and the `<use>` matrices.

## Groups (in stacking order)

```svg
<g class="slot" data-part="slot" fill="none">…</g>            transparent slot; .slot{fill:…} fills it
<g class="c1" data-part="c1" fill="#ffffff">…</g>             fills, light → dark: c1 … cN
<g class="cN" data-part="cN" fill="#…">…</g>
<g class="line" data-part="line" stroke="#353941" fill="none" constant-width linework, on top
   stroke-linecap="round" stroke-linejoin="round">
  <g stroke-width="4">…</g> <g stroke-width="8">…</g>         1–2 width classes (units = quadrant px; the
</g>                                                            scale() group brings them to viewBox units)
```

`mono.svg`: `<g class="slot">` + `<g class="ink" data-part="ink" fill="currentColor">`.
`line.svg`: `<g class="slot">` + `<g class="line" data-part="line" stroke="currentColor">`.

A drawn asset (METHOD §7) adds three things to this:

* **A class can occur in several groups.** A drawing is a stack of layers, and a colour can be
  printed below the vines and again above them. `.c2{fill:…}` recolours all of them.
* **`s1`, `s2`, … are shades.** Their paths are filled with gradients, so that a petal keeps
  its soft inner colour. Each stop has a class of its own: recolour with
  `.s1-stop{stop-color:…}`. Keep the opacity of the stops, because it gives the shade its form.
  The palette entry of a shade has `"shade": true` and the strongest colour of its stops.
* **Pen lines have mitred corners** (`stroke-linejoin="miter"`, limit 8), because the straight
  rules meet at right angles.

**The slot group is a scan thing.** A traced cartouche leaves its middle empty, so a transparent
group there is real geometry and `.slot{fill:…}` tints it. A font-derived marker's interior is
painted solid by its base fill, so a rect behind the artwork is invisible and one in front would
cover it — measured, not assumed. Those ship the number box as `data-slot` and
`catalog.json → slots[]` only, and `slots[].r`, the largest circle fitting the interior, for an
app that wants a round badge instead of a box. `qa validate` requires the group for scan assets
alone. Every asset carries `data-slot` either way, so placing something in the slot is the same
code for all 83.

Every group carries **both** `class` and `data-part` with the same name — pick whichever your
tooling prefers (`.c2 {…}`, `[data-part="c2"] {…}`).

Recolour with CSS (`.c2{fill:#…} .line{stroke:#…} .slot{fill:#…}`) or by setting the group's
attribute; because the mirrors are `<use>` clones, one change recolours all four quadrants.

**The colour is a presentation attribute, never an inline `style`, and never `var()`.** A CSS
rule of any kind overrides a presentation attribute, so both a class rule and a custom property
of your own (`.c2{fill:var(--brand)}`) work; and a file whose colours were written as
`style="fill:var(--c2,#…)"` would render *wrong* in every rasterizer without CSS-variable
support — cairosvg and resvg among them, and most mobile SVG libraries. Theming is CSS's job;
the file must be right on its own.

## meta.json (per asset)

`mushaf, asset, page, riwayah, page_px, boxes` (all detections on the page), `pick`, `slot_px`,
`slot_fill`, `viewBox`, `slot`, `palette[{class, hex, paths, stroke?}]`, `mono_paths`,
`stroke_widths_px` (in *source* pixels), `symmetry{folds, deskew_deg, axes_px, residual, baseline}`,
`provenance{…}`, and for a frame `slices{…}` and, when several prints were used,
`more_sources[]` with the `use` that was made of each.
`catalog.json` is generated from these and validated against `tests/catalog.schema.json`
(`python -m qa validate`).

## Page-frame slices

`slices/` is the source of a page frame. `color.svg`, `line.svg` and `mono.svg` are built from
it and show the border at the counts of the printed page. Every frame has these pieces:

| piece | what |
|---|---|
| `corner.svg` | the top-left corner, from the corner point to the first joint on both sides |
| `edge.svg` | the ornament between two joints |
| `joint.svg` | the flower on the axis between two repeats, `cut` units to both sides |
| `edge-short.svg` | a second, shorter edge; `mushaf-hafs-madinah-kabir` only |
| `plaque.svg`, `plaque-bar.svg` | the left end of a label plaque, and the straight lines between its ends; `mushaf-hafs-madinah-kabir` only |

A piece shows a horizontal side at the top of the page. `x` runs along the side, `y` runs from
the outermost straight line (`y = 0`) into the page. The upright sides use the same pieces with
`x` and `y` exchanged. Each group has `data-layer`, its place in the stack. Groups with the
same `data-layer` and `data-part` in different pieces become one shape in the finished border.

`catalog.json → slices` has the numbers for the assembly, in drawing units:

| key | what |
|---|---|
| `files` | the path of each piece |
| `axis` | from the corner point to the axis of the first flower |
| `repeat`, `repeat_short` | from flower to flower across `edge` and `edge-short` |
| `cut` | how far a joint reaches to both sides of its axis |
| `outset`, `inset` | how far the artwork reaches over the outer line, and how deep the band is |
| `scale` | drawing units → `viewBox` units of `color.svg` |
| `printed` | the counts of the printed page: `top`, `side`, `bottom` |
| `plaque` | `end`, `least` (shortest length), `name` and `number` (printed lengths), `text` (blank ends, top and bottom of the free space), `outset` |
| `solid` | the layers that are filled in `line` and `mono`, next to the pen lines |

The assembly has four rules. `frame()` in `@quran.ws/assets` and `qa/frame/border.py` both
follow them, and `tests/test_frame_js.py` compares the two:

1. A side is a whole number of repeats. The ornament is never stretched.
2. Both directions use one scale.
3. The second half of a side mirrors the first.
4. The counts and the scale that leave the smallest blank strip win. The strip stays outside
   the border, equal on opposite sides.

## Margin-frame slices

A margin frame is the ornament around a margin mark: the words that say where a juz, a hizb or a
part of one begins, or where a sajdah is. It has three pieces:

| piece | what |
|---|---|
| `cap.svg` | the ornament at the top, from the tip of its rod down to the bar |
| `bar.svg` | the straight lines at the sides of the words, 10 units long |
| `foot.svg` | the closed end below the bar |

`x = 0` is the axis of the ornament. `y = 0` is the tip of the rod in `cap.svg`, and the start of
the piece in the other two. The bar is the only piece that changes its length, and it consists of
straight lines. A frame ends with its foot, or with a second cap that is turned over. Groups with
the same `data-layer` and `data-part` in different pieces become one shape, as in a border.

`catalog.json → slices` has the numbers, in drawing units:

| key | what |
|---|---|
| `files` | the path of each piece |
| `width` | across all the artwork |
| `cap`, `foot` | the length of the two ends |
| `text` | the free place on the axis: `half` its width, and what stays blank from the tip on (`top`) and above the edge of the foot (`bottom`) |
| `points` | one drawing unit in printed points |
| `printed` | the mark on the printed page: `ends` (1 for a foot, 2 for a second cap) and `length` |
| `scale` | drawing units → `viewBox` units of `color.svg` |
| `solid` | the layers that are filled in `line` and `mono`, next to the pen lines |

`frame()` and `qa/frame/strip.py` choose the size in the same way. The scale is the smallest one
at which the frame is as wide as asked and its free place is as wide as the words. The length is
then the largest of three: the two ends without a bar, the height that was asked for, and the
words with the blank parts above and below them.

## Page labels

Running heads, page-number digits, margin marks and the medallions behind them are the
publisher's own outlines, taken from its Illustrator page files. One folder holds one set:
`assets/<type>/<style>/`, with `type` one of `running-heads`, `page-numbers`, `margin-marks`,
`margin-medallions`, and a style id that ends in the year of the print (`mushaf-hafs-1441`).

Each file is one label: `<g class="ink" fill="currentColor">` in a tight `viewBox`, in printed
points. `labels.json` is the index of the set:

| key | what |
|---|---|
| `id`, `of`, `number`, `text` | what the label says: `surah` 18, `juz` 15, `digit` 4, `sajdah` … |
| `file`, `view_box` | the SVG file and its size `[width, height]` in points |
| `baseline` | the baseline of the writing, from the top of the view box |
| `advance` | digits: the distance to the next digit |
| `number_slots` | margin marks: where the juz or hizb number stands, and its size |
| `medallion`, `in_medallion` | margin marks: which medallion stands behind, and the place in it |
| `slot` | medallions: the free space inside |
| `source` | the page file, its sha256, and the place of the label on that page |

`catalog.json → label_sets` lists the sets with their licence. `catalog.json → label_layouts`
has the measured positions of the labels for five prints: which side the surah name stands on,
the distance of the baseline from the border, the place of the page number and of the margin
marks, and the pages that differ. A frame names its print in `label_layout`: a border without
running heads of its own takes those of the nearest print, and a margin frame without words of
its own does the same.

The number of ends of a margin frame follows from the mark. A mark whose medallion has
`symmetry` 4 has two ends in the print, and one whose medallion has `symmetry` 2 has one.
