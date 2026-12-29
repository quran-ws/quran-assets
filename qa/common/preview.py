#!/usr/bin/env python3
"""Build demo/review.html: a review sheet of every generated asset (what it was made from,
colour SVG, mono SVG tinted via CSS `color`), with a live recolour demo per layer.

Both lineages: a scan asset shows its source and cleaned crops, a font-derived one the
extracted glyph outline it was normalised from, which is the comparison `qa quality` scores.
Below them is every label that came out of a mushaf's own page files.
Run:  python -m qa preview
"""
import json
from pathlib import Path
from qa import ROOT
WITHOUT = {"page-frame": "labels", "margin-frame": "words", "surah-header": "title", "ayah-marker": "number"}
rows = []
for meta in sorted((ROOT / "assets").glob("*/*/meta.json")):
    m = json.load(open(meta)); d = Path("..") / "assets" / meta.parent.relative_to(ROOT / "assets")
    style = meta.parent.name
    font = m.get("font")
    pal = "".join(f'<label><input type="color" value="{p["hex"]}" data-cls="{p["class"]}"> {p["class"]}</label>' for p in m.get("palette", []))
    if font:   # a font asset has no scan: it came from one glyph of one family
        where = f"{m['provenance']['family']} · {m['provenance']['glyph']} · {font['codepoint']}"
        before = (f'<figure class="svgwrap"><object data="{d}/source.svg" type="image/svg+xml"></object>'
                  f'<figcaption>source.svg — the extracted outline</figcaption></figure>')
    else:
        src = "source.jpg" if (meta.parent / "source.jpg").exists() else "source.png"
        clean = "clean.jpg" if (meta.parent / "clean.jpg").exists() else "clean.png"
        where = f"{m.get('riwayah','')} · p{m['page']}"
        shown = f'<figure><img src="{d}/{src}"><figcaption>source crop</figcaption></figure>' if (meta.parent / src).exists() else ""
        cleaned = f'<figure><img src="{d}/{clean}"><figcaption>clean ({WITHOUT[m["asset"]]} removed)</figcaption></figure>' if (meta.parent / clean).exists() else ""
        before = shown + cleaned
    rows.append(f"""
<section data-dir="{d}"><h2>{style} <small>{where} · {m['asset']} · viewBox {m.get('viewBox')}</small></h2>
<div class="grid">
 {before}
 <figure class="svgwrap"><object data="{d}/color.svg" type="image/svg+xml"></object><figcaption>color.svg — {len(m.get('palette',[]))} layers <span class="pal">{pal}</span></figcaption></figure>
 <figure><img class="mono" src="{d}/mono.svg" style="color:#1b3a5c"><figcaption>mono.svg (currentColor)  <input type="color" value="#1b3a5c" data-mono></figcaption></figure>
</div></section>""")
labels = []
for index in sorted((ROOT / "assets").glob("*/*/labels.json")):
    label_set = json.loads(index.read_text()); d = Path("..") / index.parent.relative_to(ROOT)
    cells = "".join(f'<figure><img loading="lazy" src="{d}/{label["file"]}" style="height:{label["view_box"][1] * 2.4:.0f}px;width:auto"><figcaption>{label["id"]}</figcaption></figure>'
                    for label in label_set["labels"])
    labels.append(f'<section><h2>{label_set["type"]} <small>{label_set["style"]} · {label_set["riwayah"]} · {len(label_set["labels"])} labels</small></h2><div class="labels">{cells}</div></section>')

html = f"""<!doctype html><meta charset="utf-8"><title>Mushaf ornament assets</title>
<style>body{{font:14px system-ui;margin:24px;background:#f6f3ee;color:#222}} h2 small{{font-weight:normal;color:#666;font-size:12px}}
.grid{{display:grid;gap:10px}} figure{{margin:0;background:#fff;padding:8px;border:1px solid #ddd}} img,object{{width:100%;display:block}}
figcaption{{color:#666;font-size:12px;margin-top:4px}} .pal label{{margin-left:10px}} .mono{{background:transparent}}
.labels{{display:flex;flex-wrap:wrap;gap:6px;direction:rtl}} .labels figcaption{{direction:ltr;font-size:10px}}</style>
<h1>Mushaf ornament assets</h1><p>{len(rows)} assets. Pick colours to test recolouring: the colour SVG is recoloured per layer class (c1…cN); mono uses CSS <code>color</code>.</p>
{''.join(rows)}
<h1>Page labels</h1>
{''.join(labels)}
<script>
document.querySelectorAll('input[data-cls]').forEach(i=>i.addEventListener('input',e=>{{
  const obj=e.target.closest('section').querySelector('object'); const doc=obj.contentDocument; if(!doc) return;
  doc.querySelectorAll('.'+e.target.dataset.cls).forEach(g=>g.setAttribute('fill',e.target.value));}}));
document.querySelectorAll('input[data-mono]').forEach(i=>i.addEventListener('input',e=>{{
  e.target.closest('figure').querySelector('img').style.color=e.target.value;}}));
</script>"""
(ROOT / "demo").mkdir(exist_ok=True); (ROOT / "demo" / "review.html").write_text(html)
print("wrote demo/review.html")
