#!/usr/bin/env python3
"""Generate the demo page (demo/index.html) from assets/*/*/{color,mono,line}.svg + meta.json.

Run with `python -m qa demo`. It writes the standalone demo/index.html and, in work/, the
same page without the <html>/<head> wrapper for hosted artifacts.
"""
import json, re, html
from pathlib import Path

from qa import ROOT, TYPE_DIR, style_id
A = ROOT / "assets"
out_body = ROOT / "work" / "demo_body.html"     # the page without <html>/<head>, for hosted artifacts
out_full = ROOT / "demo" / "index.html"         # the standalone file
out_body.parent.mkdir(parents=True, exist_ok=True)
GLYPH = (Path(__file__).resolve().parent / "surah_name_glyph.txt").read_text().strip()
# Reading order for the scan lineage, by mushaf; ORDER/NAMES are keyed by style id
# (`qalun-kfgqpc-1441`), which is what the directories and the catalog use.
MUSHAFS = ["hafs-kfgqpc-1414", "hafs-kfgqpc-1443-premium", "hafs-kfgqpc-1440-large", "hafs-kfgqpc-1441", "shubah-kfgqpc-1442", "warsh-kfgqpc-1440", "qalun-kfgqpc-1441", "duri-kfgqpc-1443", "susi-kfgqpc-1437"]
ORDER = [style_id("scan", m) for m in MUSHAFS]
NAMES = {style_id("scan", k): v for k, v in
         {"hafs-kfgqpc-1414": "Hafs · Madinah (Mumtaza 1414)",
          "hafs-kfgqpc-1443-premium": "Hafs · Madinah (Mumtaza)", "hafs-kfgqpc-1440-large": "Hafs · Madinah (Kabir)",
          "hafs-kfgqpc-1441": "Hafs · Madinah (1441)", "shubah-kfgqpc-1442": "Shuʿbah", "warsh-kfgqpc-1440": "Warsh", "qalun-kfgqpc-1441": "Qālūn",
          "duri-kfgqpc-1443": "al-Dūrī", "susi-kfgqpc-1437": "al-Sūsī"}.items()}

FONT_WEIGHTS = {"thin": "Thin", "extralight": "ExtraLight", "light": "Light", "regular": "Regular",
                "medium": "Medium", "semibold": "SemiBold", "bold": "Bold", "extrabold": "ExtraBold",
                "black": "Black", "regular-bold": "Regular–Bold", "regular-black": "Regular–Black"}


def font_name(style):
    """`font-010-regular-bold` -> `Design 010 · Regular–Bold`. A double suffix is a weight
    *range*: one outline shared by every weight between the two, not two weights."""
    design, _, weight = style[len("font-"):].partition("-")
    return f"Design {design} · {FONT_WEIGHTS.get(weight, weight.title())}"


def styles_for(asset_type):
    """Every style of a type that has been built, scan first, then font by design number."""
    directory = A / asset_type
    if not directory.exists():
        return []
    built = {d.name for d in directory.iterdir() if (d / "meta.json").exists()}
    return [m for m in ORDER if m in built] + sorted(m for m in built if m.startswith("font-"))


def load_svg(p, uid):
    s = p.read_text()
    s = re.sub(r'<\?xml[^>]*\?>', '', s)
    # scope: add an id so JS can find it; strip nothing else (groups + classes are the API)
    s = s.replace("<svg ", f'<svg id="{uid}" ', 1)
    # Ids are unique per file already; the demo shows a file more than once, so scope them again.
    s = re.sub(r'id="(q-[\w-]+)"', lambda m: f'id="{uid}--{m[1]}"', s)
    s = re.sub(r'href="#(q-[\w-]+)"', lambda m: f'href="#{uid}--{m[1]}"', s)
    return s.strip()

TYPES = [("surah-header", "Surah headers", "The title frame above every surah. The name slot is transparent; your calligraphic glyph is placed from <code>data-slot</code>."),
         ("page-frame", "Page frames", "The border of every page, drawn from its pieces at any shape. The ornament never stretches: a side is a whole number of repeats, and one scale serves both directions. The Kabir border has places for a surah name, a juz and a page number, each on its own switch."),
         ("margin-frame", "Margin frames", "The ornament in the margin, next to the line where a juz, a hizb or a part of one begins, or where a sajdah is. It grows with the words in it: the cap and the foot keep their shape, and only the straight lines between them get longer. A second cap can close it at the bottom. The words are the King Fahd Complex's own lettering."),
         ("ayah-marker", "Ayah markers", "The verse-end ornament with the number removed; <code>data-slot</code> is where the number goes.")]
import base64, io
try:
    from PIL import Image
except Exception: Image = None


def orig_data_uri(path, max_h=900):
    if not path or not path.exists():
        return ""
    raw = path.read_bytes()
    if Image is not None and len(raw) > 60_000:
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        if im.height > max_h: im = im.resize((int(im.width * max_h / im.height), max_h), Image.LANCZOS)
        buf = io.BytesIO(); im.save(buf, "JPEG", quality=82); return "data:image/jpeg;base64," + base64.b64encode(buf.getvalue()).decode()
    return "data:image/png;base64," + base64.b64encode(raw).decode()


def original(directory):
    """The crop of the print, or nothing for an asset whose print is not published."""
    for name in ("source.jpg", "source.png"):
        if (directory / name).exists():
            return orig_data_uri(directory / name)
    return ""


# --- live mushaf page ---------------------------------------------------------
# A real typeset page (quran-svg-pipeline, KFGQPC Hafs, page 604) with its ayah-mark
# ornaments replaced by ours, our header frame placed behind each surah name, and a
# 9-sliced page frame tiled to the page's own aspect. This is the honest test of the
# assets: they have to sit on a page, not only look good on a swatch.
PAGE_SVG = ROOT / "demo/page/604.svg"


def page_section(assets_dir):
    if not PAGE_SVG.exists():
        return ""
    page = re.sub(r"<\?xml[^>]*\?>", "", PAGE_SVG.read_text()).strip()
    page = page.replace("<svg ", '<svg id="page-svg" ', 1)
    options = "".join(f'<option value="{m}">{NAMES.get(m, m)}</option>' for m in ORDER)
    return f"""
<h2 class="sec"><span>On a real page</span> <small>KFGQPC Hafs, page 604</small></h2>
<p class="lead">The same page, dressed in each mushaf's ornaments: ayah marks swapped for ours (the page keeps its
own numbers), our surah-header frame placed behind each name from <code>data-slot</code>, and the page border
built around <em>this</em> text block from the pieces in <code>slices/</code>. Surah name, juz and page number are the
King Fahd Complex's own lettering; they stand in the border when it has places for them, and outside it when it has
none. Page geometry and text are the mushaf's own.</p>
<section class="pagedemo">
  <div class="pagectl">
    <label>Ornaments <select id="page-style">{options}</select></label>
    <label><input type="checkbox" id="page-markers" checked> ayah marks</label>
    <label><input type="checkbox" id="page-headers" checked> surah headers</label>
    <label><input type="checkbox" id="page-frame" checked> page frame</label>
    <label><input type="checkbox" class="page-label" value="surah-name" checked> surah name</label>
    <label><input type="checkbox" class="page-label" value="juz-name" checked> juz</label>
    <label><input type="checkbox" class="page-label" value="page-number" checked> page number</label>
    <label>Breathing space <input type="range" id="page-inset" min="0" max="30" step="1" value="4"></label>
    <span class="hint" id="page-note"></span>
  </div>
  <div class="pagestage">{page}</div>
</section>"""


def label(directory, entry):
    """One label: its metrics and its outline."""
    text = (directory / entry["file"]).read_text()
    return {**{key: entry[key] for key in ("view_box", "baseline", "advance") if key in entry},
            "art": re.search(r'<g class="ink"[^>]*>(.*?)</g>', text, re.S)[1]}


def page_labels(number=604):
    """The labels of the demo page, as the Hafs print sets them."""
    def on_page(entry):
        spans = [span.split("-") for span in entry.get("pages", [])]
        return any(int(span[0]) <= number <= int(span[-1]) for span in spans)

    heads, digits = (A / kind / "hafs-kfgqpc-1441" for kind in ("running-heads", "page-numbers"))
    names = json.loads((heads / "labels.json").read_text())["labels"]
    figures = {entry["number"]: entry for entry in json.loads((digits / "labels.json").read_text())["labels"]}
    return {"surah": [label(heads, e) for e in names if e["of"] == "surah" and on_page(e)],
            "juz": [label(heads, e) for e in names if e["of"] == "juz" and on_page(e)],
            "number": [label(digits, figures[int(d)]) for d in str(number)],
            "digits": [label(digits, figures[d]) for d in range(10)]}


def mark_data(sets):
    """The words that a print has in its margin frames, each with the medallion it was made for."""
    entries = lambda name: json.loads((A / name / "labels.json").read_text())["labels"]
    medallions = {entry["id"]: entry for name in sets["margin-medallions"] for entry in entries(name)}
    marks = {}
    for name in sets["margin-marks"]:
        for entry in entries(name):
            medallion = medallions[entry["medallion"]]
            marks.setdefault(entry["id"], {
                **label(A / name, entry), "text": entry["text"], "ends": 2 if medallion["symmetry"] == "4" else 1,
                "medallion": medallion["view_box"],
                "offset": round(entry["in_medallion"]["x"] + (entry["view_box"][0] - medallion["view_box"][0]) / 2, 3),
                "numbers": [{key: slot[key] for key in ("number", "center_x", "baseline", "scale", "digit_spacing")} for slot in entry.get("number_slots", [])]})
    return marks


def pieces(directory, slices):
    return {name: re.sub(r"<\?xml[^>]*\?>\s*|<metadata>.*?</metadata>", "", (directory / file).read_text(), flags=re.S)
            for name, file in slices["files"].items()}


def frame_data():
    """What `demo_frames.js` draws from: the pieces and the geometry of every frame."""
    layouts = json.loads((ROOT / "catalog.json").read_text())["label_layouts"]
    margin = {}
    for style in styles_for("margin-frames"):
        directory = A / "margin-frames" / style
        meta = json.loads((directory / "meta.json").read_text())
        margin[style] = {"slices": meta["slices"], "files": pieces(directory, meta["slices"]), "marks": meta["label_layout"]}
    frames = {}
    for style in styles_for("page-frames"):
        directory = A / "page-frames" / style
        meta = json.loads((directory / "meta.json").read_text())
        slices = meta["slices"]
        box = [float(v) for v in meta["viewBox"].split()]
        rows = slices["printed"]["side"]
        rows = ["edge"] * rows if isinstance(rows, int) else rows
        run = slices.get("run") or {}
        def step(link):
            if isinstance(link, dict):
                return link["plaque"]
            if run:
                return run["steps"][link]
            own = slices.get("lengths", {}).get(link)
            return own or (slices.get("repeat_side") or slices["repeat"] if link == "edge" else slices["repeat_short"])
        start = run["axis_side"] if run and "mid-side" in rows else slices.get("axis_side") or slices["axis"]
        tall = 2 * start + sum(step(link) for link in rows)
        tops = [slices["printed"][side] for side in ("top", "bottom")]
        outsets = [slices["plaque"]["outset"] if "plaque" in slices and any(isinstance(k, dict) for k in (row if isinstance(row, list) else []))
                   else slices["outset"] for row in tops]
        frames[style] = {"viewBox": box, "sheet": {"height": tall + sum(outsets)}, "slices": slices, "files": pieces(directory, slices)}
    return {"page-frame": frames, "margin-frame": margin,
            "marks": {name: mark_data(layouts[name]["sets"]) for name in sorted({frame["marks"] for frame in margin.values()})}}


def script_json(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def margin_choice(meta):
    """The words to choose from: those of the print that the frame belongs to."""
    marks = json.loads((ROOT / "catalog.json").read_text())["label_layouts"][meta["label_layout"]]["sets"]
    options = "".join(f'<option value="{key}">{html.escape(mark["text"])}</option>' for key, mark in mark_data(marks).items())
    return f'<label class="chip"><span class="cn">Words</span><select data-mark dir="rtl">{options}</select></label>'


def frame_panel(asset, m, meta, chips, orig, srcline):
    slices = meta["slices"]
    places = "".join(f'<label class="chip"><input type="checkbox" data-label="{role}"><span class="cn">{text}</span></label>'
                     for role, text in (("surah-name", "surah name"), ("juz-name", "juz"), ("page-number", "page number"))) if "plaque" in slices else ""
    shapes = "".join(f'<button data-shape="{key}"{" class=on" if key == "print" else ""}>{text}</button>' for key, text in
                     (("print", "Printed page"), ("phone", "Phone"), ("tablet", "Tablet"), ("laptop", "Laptop"), ("wide", "Ultrawide")))
    choice = margin_choice(meta) if asset == "margin-frame" else f'<div class="seg" role="group" aria-label="Shape">{shapes}</div>{places}'
    return f"""
<section class="panel p-{asset} p-drawn" data-m="{m}" data-asset="{asset}" data-lineage="scan">
  <header class="ph">
    <div><h2>{NAMES[m]}</h2><p class="meta">{html.escape(meta['riwayah'])} · {len(slices['files'])} pieces · {len(meta['palette'])} groups</p><p class="meta src">{srcline}</p></div>
    <div class="seg variants" role="group" aria-label="Variant"><button class="on" data-v="color">Colour</button><button data-v="grey">Grey</button><button data-v="mono">Mono</button><button data-v="line">Line</button>{'<button data-v="orig">Original</button>' if orig else ''}</div>
  </header>
  <div class="stage"><div class="drawn"></div>{f'<div class="v-orig" hidden><img src="{orig}" alt="the print that the frame was drawn from"></div>' if orig else ''}</div>
  <div class="ctl">
    <div class="shapes">{choice}</div>
    <div class="chips chips-color">{chips}<button class="reset" type="button">Reset colours</button></div>
    <div class="chips chips-one" hidden><label class="chip"><input type="color" value="#1d3f6e" data-one><span class="cn">ink</span><code>currentColor</code></label></div>
    <div class="act"><button class="copy" type="button">Copy SVG</button><span class="hint">copies the frame at this shape, with the colours above</span></div>
  </div>
</section>"""

sections = []
for asset, title, blurb in TYPES:
  panels = []
  type_dir = TYPE_DIR[asset]
  for m in styles_for(type_dir):
    d = A / type_dir / m
    meta = json.loads((d / "meta.json").read_text())
    lineage = "font" if m.startswith("font-") else "scan"
    uid = f"{asset}-{m}"
    if asset in ("page-frame", "margin-frame"):
        pv = meta["provenance"]
        chips = "".join(
            f'<label class="chip" data-cls="{p["class"]}"><input type="color" value="{p["hex"]}" data-cls="{p["class"]}" data-default="{p["hex"]}">'
            f'<span class="sw" style="background:{p["hex"]}"></span><span class="cn">{p["class"]}</span><code>{p["hex"]}</code></label>'
            for p in meta["palette"] if p["class"] != "slot" and not p.get("shade"))
        place = html.escape(f'{pv.get("file") or ""} p.{pv.get("pdf_page")}')
        url = pv.get("archive_url") or pv.get("url")
        srcline = (f'<a href="{html.escape(url)}" target="_blank" rel="noopener">{place}</a>' if url else place)
        panels.append(frame_panel(asset, m, meta, chips, original(d), srcline))
        continue
    color = load_svg(d / "color.svg", f"c-{uid}")
    grey = load_svg(d / "grey.svg", f"g-{uid}") if (d / "grey.svg").exists() else ""
    mono = load_svg(d / "mono.svg", f"m-{uid}")
    line = load_svg(d / "line.svg", f"l-{uid}") if (d / "line.svg").exists() else ""
    # A font marker has no constant-width linework and no scan to show beside it: its
    # "original" is the outline, which is what the colour variant already draws.
    orig = original(d) if lineage == "scan" else ""
    pal = [p for p in meta["palette"]]
    chips = "".join(
        f'<label class="chip" data-cls="{p["class"]}"><input type="color" value="{"#ffffff" if p["hex"]=="none" else p["hex"]}" data-cls="{p["class"]}" data-default="{p["hex"]}">'
        f'<span class="sw" style="background:{"transparent" if p["hex"]=="none" else p["hex"]}"></span><span class="cn">{ "slot" if p["class"]=="slot" else p["class"]}</span><code>{p["hex"]}</code></label>'
        for p in pal)
    sx, sy, sw, sh = [float(v) for v in meta["slot"].split()]
    pv = meta.get("provenance", {})
    if lineage == "font":
        families = html.escape(pv.get("family", ""))
        licences = sorted({src["license"]["id"] for src in pv.get("sources", [])})
        srcline = (f'{families} · glyph {html.escape(pv.get("glyph", ""))} · {html.escape(pv.get("codepoint", ""))} · '
                   f'{html.escape(", ".join(licences))}')
    elif pv:
        item, url = pv.get("archive_item"), pv.get("archive_url") or pv.get("url")
        where = f"archive.org/{item}" if item else pv.get("host") or "source"
        srcline = (f'<a href="{html.escape(url)}" target="_blank" rel="noopener">{html.escape(where)}</a> · ' if url else "") + (
            f'{html.escape(pv.get("file") or "")} p.{pv.get("pdf_page")} · crop {" ".join(map(str, pv.get("crop_box_px", [])))} px · sha256 {(pv.get("sha256") or "")[:12]}…')
    else:
        srcline = f"source {meta['source']} p.{meta['page']}"
    vbw = float(meta['viewBox'].split()[2])
    if asset == "surah-header":
        slot_html = '<svg viewBox="95.6 28.3 49.7 16.1" preserveAspectRatio="xMidYMid meet"><use href="#surah-name-glyph"/></svg>'
    elif asset == "ayah-marker":
        slot_html = '<span class="num">٢٨</span>'
    else:
        slot_html = ''
    folds = meta.get('symmetry',{}).get('folds','–')
    folds_txt = {4: '4-fold mirror', 2: 'left/right mirror', 'c2': '180° rotation', 1: 'no symmetry'}.get(folds, folds)
    panels.append(f"""
<section class="panel p-{asset}" data-m="{m}" data-asset="{asset}" data-lineage="{lineage}" data-slot="{meta['slot']}">
  <header class="ph">
    <div><h2>{NAMES.get(m) or font_name(m)}</h2><p class="meta">{html.escape(meta.get('riwayah') or '')}{' · ' if meta.get('riwayah') else ''}viewBox {meta['viewBox']} · {len(pal)} groups · {folds_txt}</p><p class="meta src">{srcline}</p></div>
    <div class="seg" role="group" aria-label="Variant"><button class="on" data-v="color">Colour</button>{'<button data-v="grey">Grey</button>' if grey else ''}<button data-v="mono">Mono</button>{'<button data-v="line">Line</button>' if line else ''}{'<button data-v="orig">Original</button>' if orig else ''}</div>
  </header>
  <div class="stage">
    <div class="v v-color">{color}</div>
    <div class="v v-grey" hidden>{grey}</div>
    <div class="v v-mono" hidden>{mono}</div>
    <div class="v v-line" hidden>{line}</div>
    {f'<div class="v v-orig" hidden><img src="{orig}" alt="original scan crop"></div>' if orig else ''}
    <div class="name" style="left:{sx/vbw*100:.3f}%;top:{sy:.2f}%;width:{sw/vbw*100:.3f}%;height:{sh:.2f}%">{slot_html}</div>
  </div>
  <div class="ctl">
    <div class="chips chips-color">{chips}<button class="reset" type="button">Reset colours</button></div>
    <div class="chips chips-grey" hidden><span class="hint">the colour drawing in neutral greys of the same lightness</span></div>
    <div class="chips chips-mono" hidden><label class="chip"><input type="color" value="#1d3f6e" data-mono><span class="sw" style="background:#1d3f6e"></span><span class="cn">ink</span><code>currentColor</code></label>
      <label class="chip"><input type="color" value="#ffffff" data-mslot data-default="none"><span class="sw" style="background:transparent"></span><span class="cn">slot</span><code>none</code></label></div>
    <div class="chips chips-orig" hidden><span class="hint">source scan crop, title included — what the pipeline started from</span></div>
    <div class="chips chips-line" hidden><label class="chip"><input type="color" value="#1e2126" data-line><span class="sw" style="background:#1e2126"></span><span class="cn">stroke</span><code>currentColor</code></label>
      <label class="chip"><input type="color" value="#ffffff" data-lslot data-default="none"><span class="sw" style="background:transparent"></span><span class="cn">slot</span><code>none</code></label>
      <span class="hint">stroke widths {" / ".join(str(v) for v in (meta.get("stroke_widths_px") or []))} px of source</span></div>
    <div class="act"><button class="copy" type="button">Copy SVG</button><span class="hint">copies the frame with the colours above (name text not included)</span></div>
  </div>
</section>""")
  # Two lineages only ever meet inside ayah-markers, so only that section needs the filter.
  scan_count = sum(1 for m in styles_for(type_dir) if not m.startswith("font-"))
  font_count = len(panels) - scan_count
  if font_count:
    count = f'{len(panels)} designs'
    filt = ('<div class="seg lineage" role="group" aria-label="Lineage">'
            f'<button class="on" data-lin="all">All {len(panels)}</button>'
            f'<button data-lin="scan">From mushafs {scan_count}</button>'
            f'<button data-lin="font">From fonts {font_count}</button></div>')
  else:
    count, filt = f'{len(panels)} mushafs', ''
  sections.append(f'<h2 class="sec"><span>{title}</span> <small>{count}</small>{filt}</h2><p class="lead">{blurb}</p>' + "".join(panels))

# The page is one file with no imports, so the module becomes plain functions.
FRAME_JS = re.sub(r"^export ", "", (ROOT / "qa/frame/frame.js").read_text(), flags=re.M) + "\n" + (Path(__file__).parent / "demo_frames.js").read_text()

body = f"""<title>Mushaf Ornaments</title>
<link rel="preconnect" href="https://fonts.googleapis.com"><link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Amiri:ital,wght@0,400;0,700;1,400&family=IBM+Plex+Sans:wght@400;500;600&family=IBM+Plex+Mono:wght@400;500&display=swap">
<style>
:root{{--bg:#f6f2e9;--bg2:#fffdf8;--ink:#1e2126;--mute:#6f6a62;--line:#ddd5c5;--acc:#1d5c8f;--acc2:#c98a2b;--chip:#efe9dc;--stage:#fbf9f3;--focus:#c98a2b}}
@media (prefers-color-scheme: dark){{:root:not([data-theme="light"]){{--bg:#15171b;--bg2:#1d2025;--ink:#ece7db;--mute:#9a958b;--line:#2e3239;--acc:#6aa7d8;--acc2:#e0a94a;--chip:#23272d;--stage:#1a1d22}}}}
:root[data-theme="dark"]{{--bg:#15171b;--bg2:#1d2025;--ink:#ece7db;--mute:#9a958b;--line:#2e3239;--acc:#6aa7d8;--acc2:#e0a94a;--chip:#23272d;--stage:#1a1d22}}
*{{box-sizing:border-box}} [hidden]{{display:none!important}} .meta a{{color:var(--acc);text-decoration:none}} .meta a:hover{{text-decoration:underline}} body{{margin:0;background:var(--bg);color:var(--ink);font:15px/1.5 "IBM Plex Sans",system-ui,sans-serif}}
.wrap{{max-width:1180px;margin:0 auto;padding:28px 24px 80px}}
h1{{font:700 34px/1.15 Amiri,Georgia,serif;margin:0;text-wrap:balance}} h1 span{{color:var(--acc)}}
.lead{{max-width:68ch;color:var(--mute);margin:8px 0 0}}
.top{{display:flex;flex-wrap:wrap;gap:20px;align-items:flex-end;justify-content:space-between;border-bottom:1px solid var(--line);padding-bottom:20px;margin-bottom:26px}}
.global{{display:flex;flex-wrap:wrap;gap:14px;align-items:center}}
.global label{{display:flex;align-items:center;gap:8px;font-size:13px;color:var(--mute)}}
.global input[type=text]{{font:18px Amiri,serif;padding:4px 10px;border:1px solid var(--line);border-radius:4px;background:var(--bg2);color:var(--ink);width:200px;direction:rtl}}
input[type=color]{{width:26px;height:26px;border:1px solid var(--line);border-radius:4px;padding:0;background:none;cursor:pointer}}
.panel{{background:var(--bg2);border:1px solid var(--line);border-radius:6px;margin:0 0 22px;overflow:hidden}}
.ph{{display:flex;justify-content:space-between;gap:16px;align-items:flex-start;padding:16px 20px 10px}}
h2{{font:700 24px/1.2 Amiri,Georgia,serif;margin:0}} .meta{{margin:2px 0 0;color:var(--mute);font-size:12.5px;font-family:"IBM Plex Mono",monospace}}
.seg{{display:flex;border:1px solid var(--line);border-radius:4px;overflow:hidden;flex:none}} .seg button{{font:500 13px "IBM Plex Sans";padding:6px 12px;border:0;background:transparent;color:var(--mute);cursor:pointer}} .seg button.on{{background:var(--acc);color:#fff}}
.stage{{position:relative;margin:0 20px;background:var(--stage-bg,var(--stage));border:1px solid var(--line);border-radius:4px;padding:18px 3%}}
.stage svg,.stage img{{width:100%;height:auto;display:block}} .p-ayah-marker .stage{{padding:0;width:200px;margin:0 auto;border:0;background:transparent}} .p-ayah-marker .stage svg,.p-ayah-marker .stage img{{width:100%}} .num{{font:700 var(--nsz,28px) Amiri,serif;color:var(--name-color,#1e2126);line-height:1}} h2.sec{{font:700 28px/1.2 Amiri,Georgia,serif;margin:34px 0 4px;border-bottom:1px solid var(--line);padding-bottom:8px;display:flex;align-items:baseline;gap:12px;flex-wrap:wrap}} h2.sec small{{font:13px 'IBM Plex Sans';color:var(--mute)}} h2.sec .seg.lineage{{margin-left:auto;align-self:center}} .v-mono{{color:#1d3f6e}} .v-line{{color:#1e2126}}
.name{{position:absolute;display:flex;align-items:center;justify-content:center;pointer-events:none;box-sizing:border-box}}
.stage .name{{left:calc(3% + var(--nx,0%) * 0.94)}}
.name svg{{width:56%;height:58%;display:block;fill:var(--name-color,#1e2126)}}
.ctl{{padding:12px 20px 16px;display:flex;flex-direction:column;gap:10px}}
.chips{{display:flex;flex-wrap:wrap;gap:8px;align-items:center}}
.chip{{display:inline-flex;align-items:center;gap:7px;background:var(--chip);border-radius:4px;padding:4px 8px 4px 4px;font-size:12.5px;cursor:pointer}}
.chip .sw{{width:16px;height:16px;border-radius:3px;border:1px solid var(--line);background-image:linear-gradient(45deg,#bbb 25%,transparent 25%,transparent 75%,#bbb 75%),linear-gradient(45deg,#bbb 25%,transparent 25%,transparent 75%,#bbb 75%);background-size:8px 8px;background-position:0 0,4px 4px}}
.chip .sw[style*="background:#"]{{background-image:none}} .chip .cn{{font-weight:500}} .chip code{{font:12px "IBM Plex Mono",monospace;color:var(--mute)}}
button.reset,button.copy{{font:500 13px "IBM Plex Sans";padding:6px 12px;border:1px solid var(--line);border-radius:4px;background:var(--bg2);color:var(--ink);cursor:pointer}} button.copy{{border-color:var(--acc);color:var(--acc)}}
button.copy.done{{background:var(--acc);color:#fff}} .act{{display:flex;gap:10px;align-items:center}} .hint{{font-size:12px;color:var(--mute)}}
button:focus-visible,input:focus-visible{{outline:2px solid var(--focus);outline-offset:2px}}
.pagedemo{{background:var(--bg2);border:1px solid var(--line);border-radius:8px;padding:14px;margin:0 0 34px}}
.pagectl{{display:flex;gap:16px;align-items:center;flex-wrap:wrap;margin-bottom:12px;font-size:13px}}
.pagectl select{{font:13px "IBM Plex Sans";padding:4px 6px;border:1px solid var(--line);border-radius:4px;background:#fff;color:var(--ink)}}
.pagestage{{background:var(--stage-bg,#fbf9f3);border:1px solid var(--line);border-radius:6px;padding:10px;display:flex;justify-content:center}}
.pagestage svg{{width:min(560px,100%);height:auto;display:block}}
.p-drawn .stage{{width:auto;margin:0 20px;padding:14px 0;border:1px solid var(--line);background:var(--stage-bg,var(--stage))}}
.p-drawn .drawn,.p-drawn .v-orig{{margin:0 auto;padding:0 10px}} .p-drawn .v-orig{{max-width:480px}} .p-margin-frame .v-orig{{max-width:190px}}
.p-margin-frame select{{font:16px Amiri,serif;padding:2px 6px;border:1px solid var(--line);border-radius:4px;background:var(--bg2);color:var(--ink)}}
.labels{{color:var(--name-color,#1e2126)}} .shapes{{display:flex;flex-wrap:wrap;gap:8px;align-items:center}} .shapes .chip input{{margin:0 0 0 4px}}
.how{{margin-top:36px;border-top:1px solid var(--line);padding-top:20px;color:var(--mute);max-width:75ch}} .how code{{font-family:"IBM Plex Mono",monospace;font-size:13px;color:var(--ink)}}
.how h3{{font:700 20px Amiri,serif;color:var(--ink);margin:0 0 6px}}
@media (max-width:640px){{.ph{{flex-direction:column}} .stage{{margin:0 10px;padding:10px 2%}} .name span{{font-size:14px}}}}
</style>
<svg width="0" height="0" style="position:absolute" aria-hidden="true"><defs><g id="surah-name-glyph"><path fill-rule="evenodd" d="M125.43 32.43c.37-.23.88-.59 1.56-1.4-.11-.05-.34-.15-.52-.28-.49-.5.39-2.03.98-1.28.33.54.22 1.08.18 1.22.19.16.36.38.22.77-.02.06-.06.08-.08.08-.1.01-.24-.23-.42-.35-.09.18-.37.69-.82 1.03-1.06.77-1.9.88-1.91.88-.49-.13.46-.43.81-.67zM113.26 31.05c.23.12.19-.11.26-.16.44.34.72.86.9 1.44.05.19.26.19.3-.04.15-.59-.04-1.69.43-2.08.27-.07.47.41.67.4.15-.13.21-.56.14-.8-.02-.04-.29-.42-.6-.45-.76.15-.75 1.29-.85 1.99-.13-.51-1.68-2.49-1.73-1.2-.02.58-.02.5.48.9zM124.09 39.69c.08.71.15 1.33.15 1.69-.02.22.14.24.2.09.33-.96.26-1.99.04-3.76-.03-.15-.72-5.12-.85-6.05 1.12 1.13.52-.11.01-1.33-.23-.46-.4-1.26-.56-.91-.04.12-.3.76-.3.79 0 .05.07.36.1.44.29 2.27.96 6.92 1.21 9.04zM135.75 30.85c.08.09.33.25.43.34.08.07.21.03.22-.07 0-.05.04-.12.08-.06.41.37.69.84.86 1.42.05.19.26.18.3-.04.15-.59-.04-1.69.43-2.08.26-.07.48.42.67.4.14-.11.21-.54.14-.8-.02-.04-.3-.42-.61-.45-.76.15-.75 1.3-.85 1.99-.11-.48-1.6-2.4-1.73-1.29-.04.39.09.59-.04.55zM101.8 31.35c.01-.08.05-.11.1-.05.46.44.69.97.81 1.34.02.07.08.12.14.12.05 0 .12-.02.12-.16.15-.57-.04-1.57.41-1.97.26-.08.4.38.58.4.04 0 .08-.01.12-.09.18-.46.14-.92-.51-1.11-.75.14-.75 1.19-.82 1.86-.31-.87-1.94-2.56-1.59-.58.13.1.6.53.64.24zM141.37 29.99h-.04c.23-.44.72-.66.98-.28.33.54.22 1.08.18 1.22.19.16.36.38.23.77-.07.17-.19.06-.26-.06-.06-.04-.21-.3-.26-.17-.13.28-.16.37-.77.89-.58.51-1.7 1.27-3.15 1.72-.19-.02-.14-.15 0-.26 1.08-.69 2.57-1.36 3.6-2.55-.11-.05-.34-.15-.52-.28-.22-.18-.13-.73.01-1zM110.28 30.79c-.17-.56.01-1.12.14-1.21.09-.18.21-.14.27.1.83 3.4.65 5.5 1.28 8.93.75 3.58 4.71 1.48 5.89.93-.24-.62-.26-1.24-.26-1.42.28-2.37 2.18-1.76 2.22.1-.02 1.1-.5 1.43-.82 1.69.45.61 1.45.48 1.46.48 1.33-.24 1.2-.56 1.16-1.12-.03-.5-1.23-8.66-1.3-9.15 0-.01.23-.6.27-.7.01-.02.03-.09.09-.09.19.12.19.4.44.91.34.92 1.03 2.06.46 1.81-.07-.04-.29-.26-.43-.39.09.59.43 2.78.7 4.53.27 2.17.53 2.75.25 4.03-.37.98-1.18 1.17-1.52 1.21-1.58.19-2.03-.56-2.27-.97-.09-.13-1.34.66-1.81.76-2.93 1.14-5.15.46-5.23-3.23-.16-1.57-.58-5.53-.99-7.2zM133.68 30.24c.23-.08.5-.52.39-.68-.23-.08-4.22 2.4-4.5 2.5-.23.12-.25.27-.31.44-.04.09-.05.22.07.22.55-.2 4.26-2.47 4.35-2.48zM107.8 31.68c.14 0 .34-.07.48-.53.03-.14.08-.26-.02-.33-.06-.02-.1.05-.12.09-.4.71-.68-.24-.38-.86.08-.23.22-.4.09-.51-.02-.01-.09-.02-.17.11-.14.23-.77 1.81.12 2.03zM142.23 30.78c.05-.15-.15-1.19-.6-.44-.16.2.39.31.6.44zM127.34 30.51c0-.07.03-.44-.2-.67-.1-.07-.2-.07-.4.23-.07.1 0 .17.13.23.16.08.44.22.47.21zM100.29 32.69c0-.19-.17-.14-.2-.01-.46.95-.95-.21-.58-1.11.08-.29.25-.53.1-.66-.03-.01-.11-.02-.19.15-.15.33-.47 1.08-.34 1.98.2.97 1.17.8 1.21-.35zM112.56 35.88c.45-.17 6.8-3.67 7.07-3.86.24-.1.61-.94.04-.62-.17.1-6.63 3.62-6.84 3.72-.33.1-.33.47-.35.67 0 .07.03.09.08.09zM107.5 33.54h.11l.35-.52.69.51c.01.02.11.01.12.01l.45-.63c.02 0 .01-.11.01-.12l-.81-.6h-.11l-.35.52-.7-.51c-.01-.02-.11-.01-.12-.01l-.45.63c-.02 0-.01.11-.01.12zM101.83 34.42c-.01.12-.1.26-.01.35.36 0 .89-.41 1.96-.87.92-.44 1.88-.89 1.95-.93.23-.11.33-.3.39-.5.07-.17-.01-.24-.24-.13-.16.07-2.35 1.13-3.02 1.45-.32.2-.97.3-1.03.63zM134.64 35.02c.11 0 .36-.06.48-.57.03-.15.09-.32-.03-.38-.07-.01-.09.08-.1.11-.1.29-.35.36-.48.1-.03-.06-.16-.38.07-1.07.04-.25.21-.44.08-.56-.07-.06-.2.13-.23.26-.18.34-.65 1.95.21 2.11zM142.22 33.03c-.26.32-.44.91-.45 1.67.02.56.67.89.87.02.04-.15.09-.3-.04-.35-.06 0-.08.08-.09.11-.1.26-.33.34-.44.1-.17-.22.15-1.28.2-1.33.05-.1.06-.22-.05-.22zM127.89 33.14h.11l.81.6c0 .01.01.12-.01.12l-.45.63c-.01 0-.12.01-.12-.01l-.7-.51-.35.52h-.11l-.8-.6c0-.01-.01-.12.01-.12l.45-.62c.01 0 .12-.01.12.01l.7.51zM97.45 37.91c.34 0 .58-.36.72-1.08.12-.5-.07-.83-.2-.39-.49 1.36-1.29-.05-.81-1.79.07-.42.27-.87.08-1-.16-.02-.18.27-.24.42-.17.54-.98 3.48.45 3.84zM143.49 37.11l-.01-.02.01-.02c.1-.24.08-.68.28-.83.25.08.47.52.54 1.17 0 .5-.02.65-.07.75-.07.21-.3.86-1.28.66-.27-.03-.75-.16-.97-.65-.27.39-.88 1.21-1.98 1.05-.27-.04-1.03-.36-1.11-1.29-.23.19-.9.72-1.27.93.03.41-.02.81-.17 1.23-.17.49-2.24 2.78-3.89 3.15-1.32.39-2.85-.2-2.81-1.89 0-.36.02-.7.05-1.03-1.24.94-2.4 1.5-3.23 1.94-.74.37-3.51.81-3.54.81-.33.06-.42-.1-.2-.23 3.64-1.38 6.68-3.11 8.27-4.82.04-.06.03-.17-.04-.31-.28-.46-1.1-2.11-1.27-2.62-.11-.22-.01-.35.03-.63.04-.23.07-.57.29-.31.12.12.96 1 1.04 1.07.29.32-.23.25-.42.26.14.24.55.96.7 1.27.6 1.28-.25 2.45-1.24 3.24-.22.82.12 2.39 1.5 2.34.38 0 1.2.05 2.98-1.36.4-.33.89-.75 1.3-1.33.13-.2.27-.54.01-.52-.66.15-2.23.61-2.5-.48-.14-2.06 1.36-3.1 2.82-.78.35-.16.93-.51 1.55-1.01.17-.12.31-.21.4-.16.23.22-.16.85.39 1.38.78.49 1.97.15 2.55-1.4.09-.21.21-.27.29-.24.26.17-.35.84-.1.99.18.19.65.48 1.2.42.16-.03.25-.09.19-.23-.09-.17-.29-.5-.29-.5zM97.34 40.2c-.03-.27.03-1 .1-1.19.02-.14-.02-.26-.11-.28-.26-.14-.91 3 .77 3.98.45.22.96.19 1.24-.36.31-.75.75-2.14 1.56-2.66.69-.38.93-.31 1.12.21 1.26 3.18 4.2.4 6.92-.54.49-.09 1.42-.17 1.46-.17l.01-.02c.03-.05.13-.21.23-.38.12-.24.32-.41.27-.57-.73-.1-1.81.06-2.75-.03-.85-.06-1.99-.2-2.36-.25.28-.22 1.07-.89 1.4-1.52.11-.23.47-.72.65-.78.78-.34.23 1.18.71 1.32.3-.17.32-.97.22-1.65-.04-.16-.13-.57-.42-.71-.44-.14-.82.31-1.22.86-.35.58-.67 1.19-1.59 1.69-1.06.6-1.66.74-1.83 1.54-.05.14.01.29.18.23.18-.14 2.02.08 3.23.26-.36.25-1.46.93-2.63 1.16-.56.13-1.37.19-1.86-.81-.21-.42-.42-1.27-1.3-.96-.84.34-1.5 1.02-1.81 1.88-.26.73-.57 1.51-.92 1.51-.35-.03-1.18-.53-1.27-1.76zM117.48 35.11c-.02 0-.01.11-.01.12l.81.6h.11c.01-.02.45-.62.46-.64v-.11l-.81-.6h-.11zM127.51 36.58c.32-.36 1.21-1.75 1.41-1.77.14.2-.2.99-.29 1.19-.06.09-.54.75-.67.93.19.11.83.49 1.01.76.36.49.17.91.07 1.28-.23.73-1.24 1.19-1.58 1.28-1.66.49-.89-2.41-.45-2.95-.44-.32-1.09-.88-1.37-1.11-.17-.11-.04-.57-.06-.95.01-.12.12-.15.21-.08.12.08 1.39.46 1.37.68-.05.18-.21.11-.43.19zM99.64 35.56c-.01.02-.45.62-.46.64v.11l.81.6h.11l.36-.52.7.51c.01.02.11.01.12.01l.45-.63c.02 0 .01-.11.01-.12l-.81-.6h-.11l-.35.52c-.02-.01-.69-.5-.71-.52zM115.09 36.33c-.14.33-.47 1.03-.34 1.94.11.66.88 1.07 1.17-.06.03-.18.09-.33-.03-.41-.18 0-.17.44-.44.45-.67-.11-.36-1.24-.13-1.82.08-.23-.07-.4-.23-.1zM136.46 38.16c-.6-.8-1.31-.37-1.41-.27-.31.57 1.46.33 1.41.27zM118.05 38.26c.07.2.4 1.07.4 1.07.13-.07 1.07-.6.87-1.01-.2-.4-.5-.84-.91-.67-.39.17-.42.41-.36.61zM127.5 37.53c-.22.45-1.33 1.76-.13 1.73.2 0 .94-.37 1.27-.67.37-.29-.87-.92-1.14-1.06zM142.05 40.28c-.3.6-.28 1.08-1.29.65-.14-.06-.38-.16-.68.17-.63.58-1.12.74-1.74.95-.48.1-1.19.55-.42.47.41-.03 1.36-.09 1.92-.71.18-.19.26-.43.72-.26.39.17.8.49 1.38-.31.37.2.95.12 1-.35.13-.3.11-.69.14-.92.02-.2-.16-.37-.23-.12-.12.35-.11.44-.07.73-.08.06-.34.2-.59.04.03-.07.05-.18.06-.24.04-.15-.09-.3-.2-.1zM111.1 40.18c-1.29.53-3.87 1.52-3.94 1.59-.28.11-.28.25-.36.46-.03.04-.05.18.05.17.57-.23 3.87-1.54 4.03-1.62.25-.01.63-.77.22-.6zM117.58 41.16c-.11.24-.69 1.77.14 1.92.12 0 .33-.07.45-.51.04-.18.09-.27-.04-.33-.14 0-.18.34-.36.33-.35-.01-.22-.87 0-1.41.06-.33-.15-.2-.19 0zM102.91 41.7c-.08.03-.63.22-1.15.41-.73.31-1.24.29-1.43.66-.11.25-.13.44.17.3.13-.06 1.98-.69 2.22-.77.13-.07.22-.11.29-.26.11-.19.2-.45-.1-.34z"/></g></defs></svg>
<div class="wrap">
<div class="top">
  <div><h1>Mushaf <span>Ornaments</span></h1><p class="lead">Surah headers, page frames, margin frames and ayah markers from nine printed mushafs, in colour, in one ink and as line art. Every printed ink is one recolourable group; each asset's slot (name, text area, number) is transparent by default and can be filled too. Pick colours, then copy the SVG.</p></div>
  <div class="global">
    <label>Background <input type="color" id="bg" value="#fbf9f3"></label>
    <label>Name colour <input type="color" id="nc" value="#1e2126"></label>
    <label><input type="checkbox" id="shownm" checked> show name in slot</label>
  </div>
</div>
{page_section(A)}
{''.join(sections)}
<div class="how"><h3>Using the files</h3>
<p>Every file records where it came from: <code>data-source-file</code> / <code>-page</code> / <code>-box</code> / <code>-url</code> on the root and a full JSON record in <code>&lt;metadata&gt;</code> (archive.org item, PDF sha256, crop box, pipeline commit). <code>catalog.json</code> lists all of it in one place.</p>
<p>Symmetric ornaments share paths with <code>&lt;use&gt;</code>; each asset declares its mirror or rotational symmetry in <code>data-symmetry</code>. Linework uses constant-width strokes (<code>&lt;g class="line" stroke=…&gt;</code>, widths in <code>meta.json</code>), with fills extended under the ink while preserving white channels and the transparent slot. <code>line.svg</code> contains the strokes alone.</p>
<p><code>color.svg</code>: one <code>&lt;g class="cN"&gt;</code> per printed colour (bottom to top, black linework last) plus <code>&lt;g class="slot" fill="none"&gt;</code>. Recolour with CSS <code>.c2{{fill:#…}}</code> or by setting the group's <code>fill</code>. <code>mono.svg</code>: one <code>&lt;g class="ink" fill="currentColor"&gt;</code> — set CSS <code>color</code>. Both carry <code>data-slot="x y w h"</code> in viewBox units (height = 100) so an app can place the surah name exactly where the calligrapher left room for it.</p></div>
</div>
<script>
(function(){{
const $=(s,r=document)=>r.querySelector(s), $$=(s,r=document)=>[...r.querySelectorAll(s)];
function setFill(svg,cls,val){{ $$('g.'+cls,svg).forEach(g=>g.setAttribute(cls==='line'?'stroke':'fill',val)); }}
function applyGlobal(){{
  const bg=$('#bg').value, nc=$('#nc').value, show=$('#shownm').checked;
  document.documentElement.style.setProperty('--stage-bg',bg);
  document.documentElement.style.setProperty('--name-color',nc);
  $$('.panel .name').forEach(n=>n.style.display=show?'':'none');
}}
function fitNames(){{ $$('.panel .name .num').forEach(n=>{{ const h=n.parentElement.getBoundingClientRect().height; n.style.fontSize=(h*0.62)+'px'; }}); }}
// Lineage filter. The two lineages only meet inside ayah-markers, so the buttons live on
// that section's heading and hide panels between it and the next heading.
$$('.seg.lineage button').forEach(b=>b.addEventListener('click',()=>{{
  const seg=b.parentElement, want=b.dataset.lin;
  $$('button',seg).forEach(x=>x.classList.toggle('on',x===b));
  let n=seg.closest('h2.sec').nextElementSibling;
  for(; n && n.tagName!=='H2'; n=n.nextElementSibling){{
    if(n.classList.contains('panel')) n.hidden = want!=='all' && n.dataset.lineage!==want;
  }}
  fitNames();
}}));
$$('#bg,#nc,#shownm').forEach(i=>i.addEventListener('input',applyGlobal));
addEventListener('resize',fitNames);
$$('.panel:not(.p-drawn)').forEach(p=>{{
  const svgC=$('.v-color svg',p), svgM=$('.v-mono svg',p);
  $$('.seg button',p).forEach(b=>b.addEventListener('click',()=>{{
    $$('.seg button',p).forEach(x=>x.classList.toggle('on',x===b));
    const v=b.dataset.v;
    for(const k of ['color','grey','mono','line','orig']) for(const e of $$('.v-'+k+',.chips-'+k,p)) e.hidden=(k!==v);
    $('.name',p).style.visibility = v==='orig' ? 'hidden' : '';
  }}));
  $$('.chips-color input[type=color]',p).forEach(i=>i.addEventListener('input',e=>{{
    setFill(svgC,i.dataset.cls,i.value); const sw=i.parentElement.querySelector('.sw'); sw.style.background=i.value; sw.style.backgroundImage='none'; i.parentElement.querySelector('code').textContent=i.value;
  }}));
  $('.reset',p).addEventListener('click',()=>$$('.chips-color input[type=color]',p).forEach(i=>{{
    const d=i.dataset.default; setFill(svgC,i.dataset.cls,d); i.value=d==='none'?'#ffffff':d; const sw=i.parentElement.querySelector('.sw');
    sw.style.background=d==='none'?'transparent':d; sw.style.backgroundImage=d==='none'?'':'none'; i.parentElement.querySelector('code').textContent=d; }}));
  $('[data-mono]',p).addEventListener('input',e=>{{ $('.v-mono',p).style.color=e.target.value; e.target.parentElement.querySelector('.sw').style.background=e.target.value; }});
  const svgL=$('.v-line svg',p);
  if(svgL){{ $('[data-line]',p).addEventListener('input',e=>{{ $('.v-line',p).style.color=e.target.value; e.target.parentElement.querySelector('.sw').style.background=e.target.value; }});
    $('[data-lslot]',p).addEventListener('input',e=>{{ setFill(svgL,'slot',e.target.value); const sw=e.target.parentElement.querySelector('.sw'); sw.style.background=e.target.value; sw.style.backgroundImage='none'; e.target.parentElement.querySelector('code').textContent=e.target.value; }}); }}
  $('[data-mslot]',p).addEventListener('input',e=>{{ setFill(svgM,'slot',e.target.value); const sw=e.target.parentElement.querySelector('.sw'); sw.style.background=e.target.value; sw.style.backgroundImage='none'; e.target.parentElement.querySelector('code').textContent=e.target.value; }});
  $('.copy',p).addEventListener('click',async()=>{{
    if($('.v-orig',p)?.hidden===false){{ return; }}
    const mono=$('.v-mono',p).hidden===false, lineV=$('.v-line',p).hidden===false; const src=lineV?svgL:(mono?svgM:svgC); const c=src.cloneNode(true); c.removeAttribute('id');
    if(mono){{ const ink=$('.v-mono',p).style.color; if(ink) $$('g.ink',c).forEach(g=>g.setAttribute('fill',ink)); }}
    if(lineV){{ const ink=$('.v-line',p).style.color; if(ink) $$('g.line',c).forEach(g=>g.setAttribute('stroke',ink)); }}
    c.innerHTML=c.innerHTML.replace(/[a-z0-9-]+--(?=q-)/g,'');
    const txt='<?xml version="1.0" encoding="UTF-8"?>\\n'+c.outerHTML; const b=$('.copy',p);
    try{{ await navigator.clipboard.writeText(txt); b.textContent='Copied'; }}catch(err){{ b.textContent='Copy blocked — select the SVG in the page source'; }}
    b.classList.add('done'); setTimeout(()=>{{b.textContent='Copy SVG';b.classList.remove('done')}},1600);
  }});
}});
applyGlobal(); if(document.fonts) document.fonts.ready.then(fitNames);
}})();

/* ---- both kinds of frame: drawn from their pieces ---- */
const FRAMES={script_json(frame_data())}, LABELS={script_json(page_labels())};
(function(){{
{FRAME_JS}
}})();

/* ---- the live page: dress a typeset mushaf page in the selected ornaments ---- */
(function(){{
  const $=(s,r=document)=>r.querySelector(s), $$=(s,r=document)=>[...r.querySelectorAll(s)];
  const page=$('#page-svg'); if(!page) return;
  const NS='http://www.w3.org/2000/svg';
  const note=$('#page-note');
  const overlayId='qa-overlay';
  const assetOf=(type,style)=>$(`.panel[data-asset="${{type}}"][data-m="${{style}}"] .v-color svg`);
  let uid=0;
  function cloneAsset(src){{
    const c=src.cloneNode(true); c.removeAttribute('id'); const tag='p'+(++uid);
    c.querySelectorAll('[id]').forEach(el=>{{
      const old=el.id, next=old+'-'+tag;
      c.querySelectorAll('use[href="#'+old+'"]').forEach(u=>u.setAttribute('href','#'+next));
      el.id=next;
    }});
    return c;
  }}
  /* an asset placed as a nested <svg>: it keeps its own viewBox, we only give it a box */
  function nested(src,x,y,w,h,fit){{
    const box=document.createElementNS(NS,'svg');
    box.setAttribute('viewBox',src.getAttribute('viewBox'));
    box.setAttribute('x',x); box.setAttribute('y',y); box.setAttribute('width',w); box.setAttribute('height',h);
    box.setAttribute('preserveAspectRatio',fit||'xMidYMid meet');
    while(src.firstChild) box.appendChild(src.firstChild);
    return box;
  }}
  /* element bbox in the page's own viewBox units */
  function boxOf(el){{
    const m=page.getScreenCTM().inverse().multiply(el.getScreenCTM()), b=el.getBBox();
    const pts=[[b.x,b.y],[b.x+b.width,b.y],[b.x,b.y+b.height],[b.x+b.width,b.y+b.height]].map(([x,y])=>{{
      const p=page.createSVGPoint(); p.x=x; p.y=y; return p.matrixTransform(m);
    }});
    const xs=pts.map(p=>p.x), ys=pts.map(p=>p.y);
    return {{x:Math.min(...xs),y:Math.min(...ys),w:Math.max(...xs)-Math.min(...xs),h:Math.max(...ys)-Math.min(...ys)}};
  }}
  const BASE_VIEWBOX=page.getAttribute('viewBox');
  function dress(){{
    const style=$('#page-style').value, gap=+$('#page-inset').value;
    page.setAttribute('viewBox',BASE_VIEWBOX);
    $$('#'+overlayId,page).forEach(n=>n.remove());
    page.querySelectorAll('[data-kind="ayah_mark_ornament"]').forEach(p=>{{ p.style.display=''; }});
    const overlay=document.createElementNS(NS,'g'); overlay.id=overlayId;
    const [vx,vy,W,H]=BASE_VIEWBOX.split(/\\s+/).map(Number);
    const wanted=$$('.page-label').filter(i=>i.checked).map(i=>i.value);
    const framed=$('#page-frame').checked;
    /* The border, or a bare box of the same air when it is switched off. */
    const built=framed?qaFrameAround(style,W,H,gap,wanted):{{x:gap,y:gap,width:W+2*gap,height:H+2*gap,inside:[],placed:null}};
    if(framed){{
      const holder=document.createElementNS(NS,'g');
      holder.innerHTML=built.svg.replace('<svg ',`<svg x="${{-built.x}}" y="${{-built.y}}" width="${{built.width}}" height="${{built.height}}" `);
      overlay.appendChild(holder);
    }}
    /* Labels that the border has no place for stand outside it, as in the Hafs print:
       the surah names at the left, the juz at the right, the number below the middle. */
    const outside=wanted.filter(role=>!built.inside.includes(role));
    const p=built.placed, left=p?p.x-built.x:-gap, top=p?p.y-built.y:-gap;
    const w=p?p.width*p.scale:W+2*gap, h=p?p.height*p.scale:H+2*gap, point=Math.min(W/293.2,H/450)*1.12;
    const over=p?p.over*p.scale:0, under=p?p.under*p.scale:0;
    const put=(labels,x,y,align,space)=>{{ const r=qaLabelRow(labels,point,space||0), g=document.createElementNS(NS,'g');
      g.setAttribute('class','labels'); g.setAttribute('transform',`translate(${{x-align*r.width}} ${{y}})`); g.innerHTML=r.markup; overlay.appendChild(g); }};
    if(outside.includes('surah-name')) put([...LABELS.surah].reverse(),left+5.45*point,top-over-5*point,0,13.61);
    if(outside.includes('juz-name')) put(LABELS.juz,left+w-5.45*point,top-over-5*point,1);
    if(outside.includes('page-number')) put(LABELS.number,left+w/2,top+h+under+13*point,.5);
    const head=outside.some(r=>r!=='page-number')?19*point:0, foot=outside.includes('page-number')?19*point:0;
    page.setAttribute('viewBox',`${{vx-built.x}} ${{vy-built.y-head}} ${{built.width}} ${{built.height+head+foot}}`);
    if($('#page-headers').checked){{
      const src=assetOf('surah-header',style);
      const slotAttr=src&&src.getAttribute('data-slot');
      const column=boxOf(page.querySelector('#content'));
      page.querySelectorAll('g.surah-name').forEach(name=>{{
        if(!src||!slotAttr) return;
        const b=boxOf(name), [sx,sy,sw,sh]=slotAttr.split(/\\s+/).map(Number);
        const vbw=Number(src.getAttribute('viewBox').split(/\\s+/)[2]);
        /* In the mushaf the header band spans the text column (Qalun: 1007 px of a 1044 px
           column), so size it to the column and let the name sit inside the slot. */
        const scale=column.w/vbw;
        const x=column.x, y=b.y+b.h/2-(sy+sh/2)*scale;
        overlay.appendChild(nested(cloneAsset(src),x,y,vbw*scale,100*scale,'none'));
      }});
    }}
    if($('#page-markers').checked){{
      const src=assetOf('ayah-marker',style);
      page.querySelectorAll('g.ayah-mark').forEach(mark=>{{
        const ornament=mark.querySelector('[data-kind="ayah_mark_ornament"]'); if(!src||!ornament) return;
        const b=boxOf(ornament);
        ornament.style.display='none';
        const vbw=Number(src.getAttribute('viewBox').split(/\\s+/)[2]);
        const h=b.h, w=h*vbw/100;
        overlay.appendChild(nested(cloneAsset(src),b.x+b.w/2-w/2,b.y,w,h));
      }});
    }}
    /* ornaments go under the text, the page's own numbers stay on top */
    page.insertBefore(overlay,page.firstChild);
    note.textContent=built.inside.length?'the labels stand in the border':'';
  }}
  $$('#page-style,#page-markers,#page-headers,#page-frame,#page-inset,.page-label').forEach(i=>i.addEventListener('input',dress));
  dress();
}})();

</script>
"""
out_body.write_text(body)
full = "<!doctype html>\n<html lang=\"en\">\n<head>\n<meta charset=\"utf-8\"><meta name=\"viewport\" content=\"width=device-width,initial-scale=1\">\n" + body.split("<style>")[0] + "<style>" + body.split("<style>",1)[1].split("</style>")[0] + "</style>\n</head>\n<body>\n" + body.split("</style>",1)[1] + "\n</body>\n</html>\n"
out_full.write_text(full)
print("panels", len(panels), "body bytes", len(body))
