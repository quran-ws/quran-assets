# Using the assets in an app

## Surah header
```html
<div class="header"><!-- inline the SVG or <img src> it; ids are unique per file, so inline as many as you like -->
  <svg …data-slot="181.9 8.6 504.3 83.6"…>…</svg>
</div>
```
Place the surah name inside the slot: read `data-slot` (viewBox units, height = 100), convert to
percentages of the rendered box (`x/vbWidth*100 %`, `y %`, `w/vbWidth*100 %`, `h %`), and absolutely
position a text or glyph element there. `demo/index.html` does exactly this with a calligraphic
glyph (`qa/common/surah_name_glyph.txt`), and the demo's live page places the header behind
the surah name of a real typeset page by aligning `data-slot` with the name's bounding box.

Recolour: `.c2{fill:var(--brand)} .line{stroke:#222}`. Mono: set `color` on the container. Line-art:
`line.svg` with `color`, and `stroke-width` can be overridden per width class if you want bolder.

## Page frame

`frame()` draws a border for a page of any size:

```js
import { get, frame, frameLayout } from "@quran.ws/assets";

const border = get("page-frames", "qalun-kfgqpc-1441");
const box = { width: 393, height: 852 };                 // any unit: px, mm, points

page.append(await frame(border, box));                   // an <svg> with this viewBox
const [area] = frameLayout(border, box).slots;           // { role: "text-area", x, y, w, h }
```

The ornament keeps its shape at every size. `frame()` chooses whole repeats and one scale for
both directions, and centres the border in the box. A blank strip of at most about 3 % of the
short side can stay around it. Put the text in `area`: the border is drawn around the text
area, not over it.

Options, next to `width` and `height`:

| option | what |
|---|---|
| `variant` | `"color"` (default), `"mono"` or `"line"`. The last two draw in `currentColor`. |
| `labels` | the places to open inside the border, see below |
| `scale` | the wanted size of one drawing unit. Without it, the band takes the same share of the short side as in the printed page. Pass a smaller scale for a thinner band. |

`frameMarkup()` takes the same options and returns the SVG as text. It needs no DOM.
`dist/frame.js` holds the two functions `layout` and `markup` without the catalog, for an app
that loads the pieces itself.

`color.svg`, `mono.svg` and `line.svg` are the finished border at the shape of the printed page.
Their interior is transparent. Do not stretch them to another shape: use `frame()`.

### Places for surah name, juz and page number

`hafs-kfgqpc-1440-large` has plaques inside its border, and each one is optional:

```js
const box = { width: 1024, height: 1366, labels: ["surah-name", "juz-name", "page-number"] };
const svg = await frame(get("page-frames", "hafs-kfgqpc-1440-large"), box);
for (const slot of frameLayout(border, box).slots) {
  // { role: "surah-name", x, y, w, h }: draw your label centred here
}
```

One name at the top gives one plaque in the middle. Two names give a plaque at each end. The
border closes where a plaque is left out. The other borders have no plaques: `labels` throws for them,
and `asset.slices.plaque` is undefined. Put the labels outside those borders, as the prints do.
`labelLayouts` has the measured distances.

## Margin frame

The ornament in the margin, around the words that say where a juz, a hizb or a part of one begins,
or where a sajdah is. `frame()` draws it around words of any size:

```js
const mark = { width: 34.4, words: [22, 18], ends: 2 };   // any unit; here printed points
const svg = await frame(get("margin-frames", "hafs-kfgqpc-1441"), mark);
const { box, slots } = frameLayout("margin-frames/hafs-kfgqpc-1441", mark);
// box: its [width, height]. slots[0]: { role: "margin-mark", x, y, w, h }, for the words
```

The cap and the foot keep their shape. The straight lines between them take up the length.

| option | what |
|---|---|
| `width` | the frame is at least this wide |
| `height` | the frame is at least this high |
| `words` | `[width, height]` of the words that have to fit in |
| `ends` | `1` closes the frame with a foot, `2` with a second cap. Without it, as in the print. |
| `variant` | as for a page frame |

Give `width` or `words`, or both. The words of the prints are in `assets/margin-marks/`. Each one
names its medallion, and the `view_box` of the medallion is the size that the print gives to the
mark. The medallions are plain silhouettes from the page files; the margin frames are the full
ornament in colour.

## Page labels

The surah names, juz and hizb names, page-number digits and margin marks of the King Fahd
Complex, as outlines:

```js
import { labelSet, labels } from "@quran.ws/assets";

const heads = await labels(labelSet("running-heads", "hafs-kfgqpc-1441"));
const name = heads.find((label) => label.of === "surah" && label.number === 18);
name.url;        // …/surah-018.svg, one <g class="ink" fill="currentColor">
name.view_box;   // [width, height] in points
name.baseline;   // from the top of the view box
```

A page number is a row of digits, left to right, each moved by the `advance` of the one before:

```js
const digits = await labels(labelSet("page-numbers", "hafs-kfgqpc-1441"));
let x = 0;
for (const figure of String(298)) {
  const digit = digits.find((label) => label.number === Number(figure));
  place(digit.url, x, -digit.baseline);
  x += digit.advance;
}
```

Surah 1 has no running head: it fills an opening page, and none of the prints puts a label there.

## Ayah marker
56 of them: 9 from mushaf scans (`qalun-kfgqpc-1441`…) and 47 taken from the `U+06DD` glyph of OFL fonts (`font-003-regular`…, a design number and a weight). Same contract,
same units; `ofType("ayah-markers", "scan" | "font")` separates them.

`data-slot` is where the number goes. Draw it centred at `cx, cy` from `catalog.json`
(`slots[0]`) and **size it by `h`, never by `w`** — `w` is the widest box the marker holds,
which is the three-digit case, and stretching one digit to it draws it about 2.7× too wide.
One centre per marker: the number sits in the same place whether it is one digit or three.

Two differences on the font-derived ones, both deliberate:

* `slots[0].r` is the largest circle that fits the marker's interior, if you would rather place
  a round badge than a box.
* there is no `slot` *group* and no `line.svg`. A traced cartouche leaves its middle empty, so a
  transparent group there is real geometry `.slot{fill:…}` can tint; a font marker's interior is
  painted solid by its base fill, so the number box ships as `data-slot` and `slots[]` only.
  Check `variants` rather than assuming the files.

The 47 centres were placed by hand and none of the boxes touches the marker's own ink.

## Page-number frame that shows the side of the page

`sided-page-number-frames` has a right and a left drawing: `color.svg` is for a right page (an odd number in the Madinah
Mushaf), `color-2.svg` for a left one, and so for `grey`, `mono` and `line`. The ornament is on the outer side of the page.

![The eight frames](img/sided-page-number-frames.png)

```js
const asset = get("sided-page-number-frames", "hafs-kfgqpc-1441");
const file = asset.variants[number % 2 ? "color" : "color-2"];
const place = asset.slots[number % 2 ? 0 : 1];            // { role: "page-number", x, y, w, h, cx, cy, page }
```

The number's place is in the middle of the box on both pages, and all frames have the same proportions of height to length, so one can take the place of
another. They are composed from the ayah markers and are not printed forms.

## Ayah markers as a font
The font-derived markers also ship as a PUA font, for text runs where an inline SVG per ayah is
too much. It is outline only — one colour, no layers, and it contains no number.

```css
@font-face { font-family: "Ayah Markers"; src: url("./fonts/AyahMarkers.otf") format("opentype"); }
.ayah-mark { font-family: "Ayah Markers"; }
```
```html
<span class="ayah-mark">&#xE000;</span>
```

The package holds no asset whose licence is unverified: the font markers of designs 014 to 020, from fonts.quran.ws, stay in the repository only, until their terms are confirmed.

`dist/fonts/font-map.json` maps each glyph to its catalog `style`, so the SVG and the glyph for a
design are the same lookup:

```js
const map = await (await fetch('fonts/font-map.json')).json();
map.glyphs.find(g => g.style === 'font-003-regular')   // {style, marker, codepoint:'U+E00A', character}
```

Codepoints are fixed per marker, so a build that excludes some markers leaves gaps rather than
shifting the rest.

## catalog.json
```js
const cat = await (await fetch('catalog.json')).json();
// A style id is always `<lineage>-<name>`: `qalun-kfgqpc-1441`, `font-003-regular`.
const qalunHeader = cat.assets.find(a => a.id === 'surah-headers/qalun-kfgqpc-1441');
qalunHeader.variants.color   // "assets/surah-headers/qalun-kfgqpc-1441/color.svg"
qalunHeader.palette          // [{name:'slot',hex:'none'},{name:'c1',hex:'#ffffff'},…,{name:'line',hex:'#353941',stroke:true}]
qalunHeader.slots[0]         // {role:'surah-name', x,y,w,h,cx,cy}
qalunHeader.lineage          // 'scan'  — always equals the style id's prefix
qalunHeader.sources[0]       // {kind:'mushaf-scan', mushaf, riwayah, file, sha256, archive_url, pdf_page, crop_box_px, …}
qalunHeader.license          // {id:'LicenseRef-KFGQPC', status:'confirmed', …}
const frame = cat.assets.find(a => a.id === 'page-frames/qalun-kfgqpc-1441');
frame.slices                 // {files:{corner,joint,edge}, axis, repeat, cut, outset, inset, scale, printed, solid}
                             // of a margin frame: {files:{cap,bar,foot}, width, cap, foot, text, points, scale, printed, solid}
cat.label_sets               // [{id:'running-heads/hafs-kfgqpc-1441', index:'assets/…/labels.json', count, kinds, license, …}]
cat.label_layouts            // {'hafs-kfgqpc-1441':{running_head, page_number, margin_mark, sets, exceptions, …}, …}
frame.label_layout           // 'qalun-kfgqpc-1443': the entry of label_layouts that goes with this border

const marker = cat.assets.find(a => a.id === 'ayah-markers/font-003-regular');
marker.variants              // {color, mono} — no `line`: a font marker has no linework
marker.slots[0]              // {role:'ayah-number', x,y,w,h,cx,cy,r}
marker.font                  // {upem:1000, advance, upem_scale, codepoint:'U+E00A', glyph:'U+06DD'}
marker.sources[0]            // {kind:'font', source, family, variant, source_url, upem, advance, license}
marker.license               // {id:'OFL-1.1', status:'confirmed', …}
```

The same data ships as a typed module: `import { assets, byId, get, ofType, url, slot, frame,
frameMarkup, frameLayout, labelSets, labelLayouts, labelSet, labels } from "@quran.ws/assets"`
(`dist/index.d.ts` has the types). `dist/sprites/<type>.svg` has one `<symbol>` sheet for the
surah headers and one for the ayah markers; inline the sheet in the DOM and
`<use href="#surah-headers-mushaf-qalun">` — an external `<use>` across files is not portable.
Frames have no sheet, because `frame()` draws each one at the size it needs.

Check `license.status` before you ship anything. 7 font-derived markers are `pending`, and the npm
package is private while any asset is not `confirmed`. The ornaments and the label sets from
mushafs are `confirmed` for all use except printing inside Saudi Arabia.
