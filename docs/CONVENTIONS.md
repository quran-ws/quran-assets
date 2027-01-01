# SVG conventions

Surah headers, page frames, margin frames and ayah markers share one contract, so an app can
treat them uniformly. The labels around the text (running heads, page numbers, margin marks) are small
files with an index of their own. [Page labels](#page-labels) describes them.

## Naming

A style id of a printed mushaf is `<riwayah>-kfgqpc-<year>[-word]`, the id that
[quran-text](https://github.com/quran-ws/quran-text) gives it in `data/mushafs.json`. The riwayah is
`hafs`, `shubah`, `warsh`, `qalun`, `duri` or `susi`. A font-derived style keeps the prefix `font-`.

| | |
|---|---|
| scan-derived (mushaf PDFs) | `qalun-kfgqpc-1441`, `hafs-kfgqpc-1440-large` |
| font-derived (OFL fonts) | `font-003-regular`, `font-010-regular-bold` |

The ids with a suffix after `1405` (`-coloured`, `-green`, `-thin-lines` and so on) are colour or line
variants of this library and are not in quran-text's list.

### Names before 0.2.0

The package resolves the old ids in 0.2.0. Folder paths, sprite symbol ids and `data-` attributes use
the new names only.

<!-- old names -->
| old | new |
|---|---|
| `douri-kfqc-1443` | `duri-kfgqpc-1443` |
| `hafs-kfqc-1414` | `hafs-kfgqpc-1414` |
| `hafs-kfqc-1440-large` | `hafs-kfgqpc-1440-large` |
| `hafs-kfqc-1441` | `hafs-kfgqpc-1441` |
| `hafs-kfqc-1443-premium` | `hafs-kfgqpc-1443-premium` |
| `qalon-kfqc-1441` | `qalun-kfgqpc-1441` |
| `qalon-kfqc-1443` | `qalun-kfgqpc-1443` |
| `shubah-kfqc-1442` | `shubah-kfgqpc-1442` |
| `sousi-kfqc-1437` | `susi-kfgqpc-1437` |
| `warsh-kfqc-1440` | `warsh-kfgqpc-1440` |
| `warsh-kfqc-1442` | `warsh-kfgqpc-1442` |
<!-- /old names -->

One rule, no exceptions, applied to every type — so a mushaf's header, frames and marker still
share a style id (`surah-headers/qalun-kfgqpc-1441`, `page-frames/qalun-kfgqpc-1441`,
`margin-frames/qalun-kfgqpc-1441`, `ayah-markers/qalun-kfgqpc-1441`), while the 47 font-derived markers
sit in the same `assets/ayah-markers/` directory without a second naming vocabulary growing
beside the first.
`qa.style_id` / `qa.split_style` mint and parse it; `catalog.json → lineage` is derived from
the prefix, never written by hand.

The bare names stay bare where they are not asset ids: `sources/mushafs.json` and
`qa/jobs/<type>.json` describe mushafs, not assets, and key on `qalun`.

A further drawing that Quran.ws makes of a print's ornament (one ink, greys, another line weight) is
a style of its own, `<print>-<variant>` (`hafs-kfgqpc-1405-thin-lines`). Its job names
the print in `mushaf` and the drawing in `variant`, `data-mushaf` stays the print, and its source
notes (`provenance.note`) say that it is not a printed form.

## File set per asset (`assets/<type>/<style>/`)

| file | what |
|---|---|
| `color.svg` | full-colour, recolourable by group |
| `grey.svg` | `color.svg` in neutral greys of the same lightness, made by `qa variants` |
| `mono.svg` | one-colour silhouette, `currentColor` |
| `line.svg` | linework only, constant-width strokes, `currentColor` |
| `meta.json` | palette, slot, viewBox, stroke widths, symmetry, provenance, detection boxes |
| `source.png` / `source.jpg` | the raw crop from the scan (title / text / number included); absent when the scan is not published |
| `clean.png` / `clean.jpg` | the cleaned crop that was traced, or that the drawing is compared with; absent when the scan is not published |
| `slices/` | drawn assets only: the pieces that the files above are built from |

Not every asset has every file, so read `catalog.json → variants` rather than assuming them.

### The four variants

Every item with colours comes as `color`, `grey`, `mono` (black, filled) and `line` (black
lines); the pages of an opening frame also as `color-2`, `grey-2`, `mono-2`, `line-2`. An item
with one paint is one ink by nature and needs only what it has.

`grey.svg` is never edited. `python -m qa variants` makes it from `color.svg`: the same paths,
order and transparency; each fill, stroke and gradient stop becomes the neutral grey of the
same CIE L*. Colours closer than 8 L* are pushed apart (less where an item has too many colours
for that), their order stays, the darkest stays as dark and white stays white. A frame with
slices also gets the table `colour → grey` in `slices.grey`, which `frame.js` uses for
`variant: "grey"`. `mono` and `line` are drawings and come from the item's builder; where one
cannot be made well, `qa/variant-exceptions.json` says which and why, and `qa validate`
refuses any other gap.
A font-derived marker ships `color.svg`, `mono.svg`, `meta.json` and `source.svg` (the extracted
glyph outline, its provenance crop): it has no constant-width linework, so no `line.svg`, and no
scan, so no `clean.png`.

## Root element

```svg
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 <w> 100"
     data-style="qalun-kfgqpc-1441" data-lineage="scan" data-mushaf="qalun-kfgqpc-1441"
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

## Every key of meta.json

`qa validate` refuses a key that is not listed here.

| key | what |
|---|---|
| `mushaf`, `riwayah` | the print and its reading |
| `asset` | the type, in the singular |
| `style`, `variant`, `form`, `lineage` | the folder name, a further form of it, and `scan` or `font` |
| `source`, `provenance`, `more_sources` | the file the asset was made from, the page and box in it, and other prints that were used, each with its `use` |
| `page`, `pages` | the page of the print; `pages` when the asset has several |
| `page_px`, `boxes`, `pick`, `slot_px`, `slot_fill` | a trace from a page picture: its size, every place the ornament was found, the one that was traced, and the free place and its colour in pixels |
| `viewBox`, `slot`, `slots`, `slot_circle` | the box of `color.svg`, its free places, and for a font marker the largest circle inside it |
| `palette`, `mono_classes`, `mono_paths`, `source_parts` | the colour groups, the groups that make the one-ink drawing and its paths, and for a font marker the source part of each group |
| `stroke_widths_px`, `symmetry` | pen widths in source pixels, and the symmetry that was used |
| `ground` | the tint of the page behind the holes of the drawing, as the print has it |
| `opening` | a medallion only: its inks inside the decorated frame of its own print's opening pages, `{palette name: colour}`; without it, the inks of every page |
| `differences`, `notes`, `note` | known departures from the print, and other remarks, written by hand |
| `redraw` | when and how the drawing was drawn again |
| `parts` | the parts of a page that is built from several drawings |
| `left_out`, `left_out_note` | the areas of the print that are not drawn because they are text areas, and why |
| `slices` | a frame: the pieces and the numbers to put them together (see below) |
| `grey` | the grey of each colour of the pieces |
| `font` | a font marker: the codepoint and glyph of its source |
| `label_layout`, `no_page_frame` | the print whose labels go with a frame; why a margin frame has no page frame yet |
| `label_layout_own` | a frame whose own print letters otherwise than the print `label_layout` names: engine 1.1 takes this one, 1.0 the other |
| `ring_scale` | an ayah marker's size against the ring its print draws; `catalog.json` carries it as it stands here |
| `license_key` | which licence of `qa/licenses.json` covers the asset |
| `generated` | the day the files were written |

## Page-frame slices

`slices/` is the source of a page frame. `color.svg`, `line.svg` and `mono.svg` are built from
it and show the border at the counts of the printed page. Every frame has these pieces:

| piece | what |
|---|---|
| `corner.svg` | the top-left corner, from the corner point to the first joint on both sides |
| `edge.svg` | the ornament between two joints |
| `joint.svg` | the flower on the axis between two repeats, `cut` units to both sides |
| `edge-short.svg` | a second, shorter edge; `hafs-kfgqpc-1440-large` only |
| `mid.svg` | a middle knot that only one head of a book has, a link of that side: `page-frames/hafs-kfgqpc-1440-quarter-yasin/juz-30`. A link shorter than two `cut`s holds the whole meeting, from the plaque lines before it to those after it: `.../long`, where the two places do not stand the same distance from the flower |
| `centre.svg`, `edge-bottom.svg` | other links of a side with a length of their own (`lengths`), where the print draws them; the rub' Yasin, juz' Tabarak and juz' Qad Sami books |
| `joint-<link>.svg`, `plaque-<link>.svg`, `plaque-bar-<link>.svg` | the joint, the plaque end or the plaque lines as the print draws them beside `<link>`; a joint of this kind is drawn with the link on its right |
| `plaque.svg`, `plaque-bar.svg` | the left end of a label plaque, and the straight lines between its ends |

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
| `lengths` | the same for the other links, by name |
| `cut` | how far a joint reaches to both sides of its axis |
| `outset`, `inset` | how far the artwork reaches over the outer line, and how deep the band is |
| `scale` | drawing units → `viewBox` units of `color.svg` |
| `printed` | the counts of the printed page: `top`, `side`, `bottom` |
| `printed_page` | where the frame stands around the pages of its own mushaf: `size` of the page, `blank` above and below its header, the box `[x, y, w, h]` of the finished drawing on a `right` and a `left` page, and the `band` the lines stand in; all in page units |
| `plaque` | `end`, `least` (shortest length), `name` and `number` (printed lengths), `text` (blank ends, top and bottom of the free space), `outset` |
| `solid` | the layers that are filled in `line` and `mono`, next to the pen lines |
| `holes` | the layers that are cut out of an ink silhouette in `line` and `mono` |
| `turned` | `top`, `right`, `bottom`, `left`: the edges the print turns on its own pages (rule 3) |
| `left_page` | `mirrored`: the left pages carry the mirror image of the frame (rule 5) |
| `stretch` | the print shows the frame this much higher than wide; the finished files do too, the pieces do not |

The assembly has five rules. `frame()` in `@quran.ws/assets` and `qa/frame/border.py` both
follow them, and `tests/test_frame_js.py` compares the two:

1. A side is a whole number of repeats. The ornament is never stretched.
2. Both directions use one scale.
3. The second half of a side mirrors the first. A print that turns single rings of the weave says
   which in `slices.turned`: for each of `top`, `right`, `bottom` and `left` a list of positions,
   counted from 0 over every link of that side of `slices.printed` (joints and corners are not
   counted), `top` and `bottom` from left to right, `left` and `right` from the top down; these are
   sides of the frame, not pages. A listed link is drawn the other way round along its side from
   what the plain rule draws. Only an `edge` can be listed (on `left` and `right`, `edge-side` where
   there is one), and a side with none is left out. It holds at the printed counts alone: at any
   other count, and for a reader that does not know the key, the sides are the plain ones. A ring
   on the arm of a corner is part of the corner slice.
4. The counts and the scale that leave the smallest blank strip win. The strip stays outside
   the border, equal on opposite sides.
5. A frame is always measured and drawn as its print's right pages have it, those of an odd page
   number. Where `slices.left_page` is `mirrored`, the pages of an even number carry the whole ring,
   corners and turned edges with it, mirrored about its vertical middle line. The number of the page
   decides, not the side of a screen it is shown on, and the same holds on another mushaf's pages.
   The writing, the places for numbers and the side marks are not mirrored. Without the key both
   pages carry the same frame. `mirrored` is the only value.
   This rule is for whoever places a frame on a page; a single composed frame is the right page's.

### Two layouts of a page frame

`slices.printed` names the pieces of the printed page: `top` and `bottom` from left to right, `side`
from top to bottom. A number means that many plain edges, `{"plaque": n}` a plaque of length `n`,
a name is a piece. All lengths are in drawing units. The layout is one of two; a frame with a `run`
key has the second.

**Repeats** (no `run`). A side is `axis` + the links + `axis`, with a joint between two links.

| key | what |
|---|---|
| `axis` | from the corner point to the first joint |
| `axis_side` | the same for the upright sides; absent: `axis` |
| `repeat`, `repeat_short` | the length of the link `edge`, and of `edge-short` |
| `repeat_side` | the length of `edge` on an upright side; absent: `repeat` |
| `lengths` | the length of every other link, by name |

Example, `hafs-kfgqpc-1440-large`: `axis` 40.17, `lengths` `{"edge-bottom": 393.33}`, `repeat_short`
255.1. The bottom is `["edge-bottom", {"plaque": 255.1}, "edge-bottom"]`: 40.17 + 393.33 + 255.1 + 393.33
+ 40.17 = 1122.1. The top, `[{"plaque": 393.33}, "edge-short", {"plaque": 393.33}]`, is as long.

**Units** (`run`). The vine is not a repeating tile: each unit of a half side is a piece of its own.
A side is `half + middle piece + half reversed`, the second half mirrored. There are no joints. The
piece `rail` is stretched from corner to corner.

| key | what |
|---|---|
| `run.top`, `run.side` | the units of a half top and of a half side, from the corner to the middle |
| `run.bottom` | the units of a half bottom; absent: the bottom is the top |
| `run.steps` | the length of every unit and middle piece (`mid`, `mid-side`, `mid-bottom`) |
| `run.axis_side` | from the corner to the first unit of an upright side; `axis` is that of the top and bottom |
| `run.spare` | for `top`, `side`, `bottom`: the unit that is repeated to make a side longer |
| `run.after` | the unit after which the spare ones go; absent: where the spare unit first stands |
| `run.drop` | the units that are left out, in this order, to make a side shorter; one entry removes one unit of that name, the one nearest the middle |
| `run.even` | a single knot: with one spare unit it takes the place of the middle piece, so a side also grows by one knot |
| `run.text` | for a unit or middle piece with a cartouche, its free place `[x0, y0, x1, y1]` in the piece |
| `run.over` | how far a piece stands out over the outer line, for the pieces that do |

Example, `hafs-kfgqpc-1440-medium`: `run.side` `["s2","s2","s2"]`, `axis_side` 831, `steps.s2` 604,
`steps.mid-side` 1208. The printed side is `s2 s2 s2 mid-side s2 s2 s2`, so it is
2 x 831 + 6 x 604 + 1208 = 6494 long. `spare.side` is `s2`: the next longer side has one more
`s2` in each half, 7702 long.

### A side that is not a repeating tile

`hafs-kfgqpc-1405-coloured` is drawn by hand along each half side: the units of the vine
differ in length and in small ways, top and bottom are mirror images, so are left and right, and
the upright sides differ from the top. Its pieces are:

| piece | what |
|---|---|
| `corner.svg` | the corner with both arms up to the first unit, and the corners of the straight lines |
| `mid.svg`, `mid-side.svg` | the piece in the middle of the top or bottom, and of an upright side |
| `u1.svg` … `u4.svg`, `s1.svg` … `s7.svg` | the units of a half top (`u`) and of a half side (`s`), from the corner to the middle |
| `u2r.svg`, `s3r.svg` | the pieces that a longer side repeats |
| `rail.svg` | the straight lines, 10 units long, stretched into one piece from corner to corner |

`slices.run` has `top` and `side` (the units in printed order), `axis_side` (the corner length of
the upright sides; `axis` is that of the top), `steps` (the length of every piece), `drop`, `spare`
and `after`. A side is `half + mid + half reversed`. At its own size the half has every unit in the
printed order, and the frame is the print. A shorter side leaves units out in the order of `drop`,
which starts with the units whose two cut ends are most alike. A longer one repeats the `spare`
piece after the unit that `after` names. The spare piece is a piece of its own, made from that unit
and the one that follows it in print: it begins as the following unit and runs over into the named
unit along a path where the two drawings agree. So every join of a longer side is a join of the
print. It is `u2r` after `u2` at the top and `s3r` after `s3` at the sides. There are no joints,
and the straight lines are never cut.

`hafs-kfgqpc-1441-pocket` has the same kind of drawing, with three more fields. `run.bottom` lists the
units of a half bottom where the bottom differs from the top (its middle piece is `mid-bottom.svg`);
without it the bottom is the top. `run.text` gives, for a unit that holds a cartouche, the free place
inside it as `[x0, y0, x1, y1]` in the units of that piece; these become the label places. Every
join of a run piece reaches a quarter of a unit over its neighbour, so no pale seam shows between
them; both sides of a join carry the same ink there (`tests/test_run_joins.py`).

A run grows only by whole units of the print. On a box whose shape it cannot reach that way, a
blank strip stays outside the border (4.1 % of the short side on a square box for `hafs-kfgqpc-1441-pocket`).
That is wanted: no unit is stretched.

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

Where the oval of a print shares no cap with its other forms, it is one whole piece, `oval.svg`, drawn
as it is (`y = 0` at the tip of its upper rod). Its length is `printed.two`, its free place `text.ring`.

`catalog.json → slices` has the numbers, in drawing units:

| key | what |
|---|---|
| `files` | the path of each piece |
| `width` | across all the artwork |
| `cap`, `foot` | the length of the two ends |
| `pointed` | a margin frame or page frame whose lines meet in sharp points: two lines that meet sharper than 53 degrees are not joined |
| `one_outline` | where units of one paint meet they are drawn as one outline, so no light line shows at the joint; a browser build of the frame must do the same (`frame.js` does) |
| `join`, `pair` | where the side lines leave a `cap2`; two caps are mirror images of the single one |
| `holes` | the layers that are cut out of an ink silhouette in `line` and `mono` |
| `text` | the free place on the axis: `half` its width, and what stays blank from the tip on (`top`) and above the edge of the foot (`bottom`) |
| `points` | one drawing unit in printed points |
| `printed` | the mark on the printed page: `ends` (1 for a foot, 2 for a second cap) and `length` |
| `scale` | drawing units → `viewBox` units of `color.svg` |
| `solid` | the layers that are filled in `line` and `mono`, next to the pen lines |

`frame()` and `qa/frame/strip.py` choose the size in the same way. The scale is the smallest one
at which the frame is as wide as asked and its free place is as wide as the words. The length is
then the largest of three: the two ends without a bar, the height that was asked for, and the
words with the blank parts above and below them.

Every margin frame has a page frame of the same style. One whose page frame is still to come says why in
`no_page_frame` of its job, which `meta.json` repeats.

### A further form of an asset

A print can draw a second ornament for the same purpose, as the note box of a saktah (`saktah-note`)
next to the margin frame. Its job carries `form`, its files stand in
`assets/<type>/<style>/<form>/`, its catalog id is `<type>/<style>/<form>` and it names `form`.
`get(type, style)` is the main form; `get(type, style, form)` the further one. It has the same
pieces and numbers as its type and passes the same tests.

## Opening frames

`assets/opening-frames/<style>/` holds the frames of mushaf pages 1 and 2. Each page is one whole
drawing: `slices/page-1.svg` and `slices/page-2.svg`, both in the same box. `color.svg`, `line.svg`
and `mono.svg` are page 1; `color-2.svg`, `line-2.svg` and `mono-2.svg` are page 2. Each file names
its page in `data-page`. The places for the text and the surah name are empty: no Quran text, no
ayah markers and no surah name. In `meta.json` and the catalog, each slot names its `page`.

Fields of a traced drawing lie one inside the other. For `line` and `mono`, the job field `nested`
`{"3": 4}` cuts layer 4 out of layer 3.

`lace` is the thin white pattern a print lays behind the text of an opening page. It is a part of its
own, on top of the fields and clipped to the text circle: `.lace{display:none}` switches it off. It is
in `color` and `grey` and not in `line` or `mono`.

## Title pages, covers, end pieces and back matter

`assets/{title-pages,covers,end-pieces,back-matter}/<style>/` hold the leaves that stand outside the
text. The job files are `qa/jobs/<type>.json`; `qa/sheet.py` builds them.

A leaf is made of parts, one drawing each in `slices/<part>.svg`, all in one box:

| part | what |
|---|---|
| `frame`, `frame-gift` | the rules or border of the leaf |
| `field` | the patterned ground inside the frame |
| `panels` | the panels or arches that hold a written title |
| `corners` | the corner pieces and the side ornament between them |
| `medallion`, `medallion-gift`, `medallion-end`, `rosette` | the central ornament |
| `dividers` | brackets, ropes and rules between the parts |
| `title-mushaf`, `title-complex`, `title-quran`, `title-index` | a written title, in the outlines of the print |
| `table` | the rules and row tints of the index of surahs, as true boxes |
| `tint` | a ground the book prints on purpose. It is in `slices/` only, not in the built pages |

`color.svg`, `line.svg` and `mono.svg` are the first leaf; `color-2.svg` and `color-3.svg` are the
next leaves, and name their leaf in `data-page`. A part that is the same in all four quarters holds
only its upper left quarter, and the built file mirrors it with `<use>`. `meta.json` lists the parts
(`parts`, with `mirrored`) and the parts of each leaf, bottom first (`pages`).

Bare paper is transparent. No Quran text, no running text, no names and numbers of an index and no
seal is drawn; `slots` say where text stood. Outlines are traced from the print with the curve step
of the mushaf tracing (setting A); straight rules of a table are true boxes.

## Page labels

Running heads, page-number digits, margin marks and the medallions behind them are the
publisher's own outlines, taken from its Illustrator page files. One folder holds one set:
`assets/<type>/<style>/`, with `type` one of `running-heads`, `page-numbers`, `margin-marks`,
`margin-medallions` (and the written sets below), and a style id that ends in the year of the print (`hafs-kfgqpc-1441`).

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

Some numbers do not stand on the baseline of their slot. `digit_offsets` of a number slot maps such a
number to one value for each digit, left to right, in points, to add to the baseline (down is
positive). In `hafs-kfgqpc-1441` these are hizb 30, juz 20 and juz 30: their zero stands lower.

### Written parts and scan-traced sets

Four more types hold writing that stands in the text block: `surah-names` (the name above a surah),
`ayah-numbers` (the figures of the ayah markers and how they sit), `basmalas` and `text-signs`
(hizb star, sajdah sign and line, saktah). A set whose print has no vector original has
`"lineage": "scan"` in `labels.json` and in every file; its `source` names a scan that is not
distributed. The side writing (page heads, page numbers, margin words) and the surah names of the
1405 and 1414 mushafs come in a later release.
The index tables of the 1405 and 1414 mushafs and the Complex's two lines on the 1414 title page come
in a later release too; that panel of the title page is empty.

Running heads, page-number digits, margin marks and the medallions behind them are the
publisher's own outlines, taken from its Illustrator page files. One folder holds one set:
`assets/<type>/<style>/`, with `type` one of `running-heads`, `page-numbers`, `margin-marks`,
`margin-medallions`, and a style id that ends in the year of the print (`hafs-kfgqpc-1441`).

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
### Written sets of the text block

`surah-names`, `ayah-numbers`, `basmalas` and `text-signs` hold what is written inside the text
block: the name in each surah header, the figures of the ayah markers, the basmala in each form
the print has, the hizb star, the sajdah sign and the sajdah line. No Quran text and no pause
mark is in them. The Hafs outlines are those of the page files; the other books are read from
quran-ws/quran-svg (`source.file` is `<book>/kfgqpc/svg/NNN.svg`).

| key | what |
|---|---|
| `id` `number_018`, `uses` | an ayah number as the print draws it, and how many markers have it |
| `left_bearing`, `advance` | ayah digits: for setting a number out of digits |
| `layout` | ayah numbers (top of the index): the gap between figures, how far the zero and the five stand above the baseline |
| `before_surahs` | basmalas: the surahs that the form stands before |
| `size` | surah names: `opening-page` on the two names of the opening pages |

A number of one figure is the same outline as its digit. Many numbers of three figures are
narrower in the print than their digits side by side, so use `number_NNN` for the exact form.

`qa labels` checks them too: give it the folder of page files (`1441-AI-hafs` for Hafs,
`quran-svg/mushafs` for the other books: the editions `shubah-kfgqpc-1443`, `duri-kfgqpc-1443`,
`warsh-kfgqpc-1442` and `qalun-kfgqpc-1443`).

`catalog.json → label_sets` lists the sets with their licence. `catalog.json → label_layouts`
has the measured positions of the labels for five prints: which side the surah name stands on,
the distance of the baseline from the border, the place of the page number and of the margin
marks, and the pages that differ. A frame names its print in `label_layout`: a border without
running heads of its own takes those of the nearest print, and a margin frame without words of
its own does the same.

The number of ends of a margin frame follows from the mark. A mark whose medallion has
`symmetry` 4 has two ends in the print, and one whose medallion has `symmetry` 2 has one.
