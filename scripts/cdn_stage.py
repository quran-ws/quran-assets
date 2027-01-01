"""Stage one release of quran-assets for cdn.quran.ws from its release zip. Uploads nothing.

    python3 scripts/cdn_stage.py quran-assets-v0.2.0.zip v0.2.0 dist/cdn

Writes <out>/<version>/ as hard files, and <out>/<version>.files.tsv (key, bytes, sha256), the list
that publish-cdn.sh uploads. Every drawing is byte for byte the one in the zip:

    <version>/manifest.json                      the mushafs of this version and the files beside them
    <version>/quran-assets-<version>.zip         the release zip itself: the package, with index.js and frame.js
    <version>/{catalog.json,aliases.json,LICENSE.md,LICENSES.md,sprites/,fonts/}
    <version>/<mushaf id>/manifest.json          its files
    <version>/<mushaf id>/<kind>/...             the folder assets/<kind>/<mushaf id>/ of the package
    <version>/<mushaf id>/<mushaf id>.zip        all of one mushaf, with the licences
    <version>/<mushaf id>/<kind>.zip             one kind of it

assets/<kind>/<mushaf id>/x of the package is <version>/<mushaf id>/<kind>/x here.
"""
import collections
import hashlib
import io
import json
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from pathlib import Path

HOST = "https://cdn.quran.ws/assets"
# the order of the catalog, then of the label sets; the engine's ornament files use the same names and order
KINDS = ["surah-headers", "page-frames", "margin-frames", "ayah-markers", "opening-frames", "title-pages",
         "covers", "end-pieces", "back-matter", "sided-page-number-frames", "page-number-frames", "running-heads", "page-numbers", "margin-marks",
         "margin-medallions", "surah-names", "ayah-numbers", "basmalas", "text-signs"]
VARIANTS = ("color", "grey", "mono", "line")
PRIVATE = re.compile(rb"/home/|/mnt/|/media/|/Users/|BEGIN [A-Z ]*PRIVATE KEY")


def digest(data):
    return hashlib.sha256(data).hexdigest()


def pretty(data):
    return (json.dumps(data, indent=2, ensure_ascii=False) + "\n").encode()


def archive(members):
    """A zip that is the same bytes every time it is built."""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w") as z:
        for name, data in sorted(members.items()):
            info = zipfile.ZipInfo(name, (1980, 1, 1, 0, 0, 0))
            info.external_attr = 0o644 << 16
            z.writestr(info, data, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    return out.getvalue()


def view_size(data):
    box = ET.fromstring(data).get("viewBox")
    return [float(v) for v in box.split()[2:]] if box else None


def main(source, version, out):
    with zipfile.ZipFile(source) as z:
        package = {n: z.read(n) for n in z.namelist() if not n.endswith("/")}
    info = json.loads(package["package.json"])
    assert "v" + info["version"] == version, f"the zip is {info['version']}, not {version}"
    assert not info["private"] and not info["quranAssets"]["unconfirmedLicenses"], "unconfirmed licences in the package"
    catalog = json.loads(package["catalog.json"])
    entries = {e["id"]: e for e in catalog["assets"] + catalog["label_sets"]}
    bad = [i for i, e in entries.items() if e["license"]["status"] != "confirmed" or e["license"]["id"] == "unverified"]
    assert not bad, f"not redistributable: {bad}"
    private = sorted(n for n, d in package.items() if PRIVATE.search(d))
    assert not private, f"private strings in {private[:5]}"

    staged = {}                                    # key below <version>/ -> bytes
    mushafs = collections.defaultdict(list)        # style -> records
    for name, data in package.items():
        parts = name.split("/")
        if parts[0] != "assets":
            if parts[0] in ("catalog.json", "aliases.json", "LICENSE.md", "LICENSES.md", "sprites", "fonts"):
                staged[name] = data
            continue
        kind, style, rest = parts[1], parts[2], parts[3:]
        assert kind in KINDS, kind
        key = f"{style}/{kind}/{'/'.join(rest)}"
        staged[key] = data
        form = rest[0] if len(rest) > 1 and rest[0] != "slices" else None
        entry = entries["/".join(filter(None, [kind, style, form]))]
        leaf = rest[-1]
        stem = leaf.rsplit(".", 1)[0]
        role = ("meta" if leaf == "meta.json" else "index" if leaf == "labels.json" else "slice" if "slices" in rest
                else "label" if "count" in entry else "drawing")
        variant, _, page = stem.partition("-")
        record = {"kind": kind, "id": entry["id"], **({"form": form} if form else {}), "role": role,
                  "variant": variant if role == "drawing" and variant in VARIANTS else None,
                  **({"page": int(page or 1)} if role == "drawing" and kind in ("opening-frames", "title-pages") else {}),
                  "file": f"{kind}/{'/'.join(rest)}", "bytes": len(data), "sha256": digest(data),
                  "size": view_size(data) if leaf.endswith(".svg") else None,
                  "units": entry["units"] if leaf.endswith(".svg") and "units" in entry else None,
                  "license": {"id": entry["license"]["id"], "status": entry["license"]["status"]}}
        mushafs[style].append(record)

    licences = {n: package[n] for n in ("LICENSE.md", "LICENSES.md")}
    index = []
    for style in sorted(mushafs):
        records = sorted(mushafs[style], key=lambda r: (KINDS.index(r["kind"]), r["file"]))
        kinds = [k for k in KINDS if any(r["kind"] == k for r in records)]
        mine = [entries[r["id"]] for r in records]
        font = mine[0]["lineage"] == "font"
        zips = []
        if not font:                               # a font marker is four small files: no zips
            for kind in [None, *kinds]:
                members = {f"{style}/{r['file']}": staged[f"{style}/{r['file']}"] for r in records if kind in (None, r["kind"])}
                data = archive({**members, **licences})
                name = f"{kind or style}.zip"
                staged[f"{style}/{name}"] = data
                zips.append({"kind": kind, "file": name, "bytes": len(data), "sha256": digest(data), "files": len(members)})
        attribution = sorted({e["license"].get("attribution") for e in mine} - {None})
        manifest = pretty({"mushaf": style, "version": version, "base": f"{HOST}/{version}/{style}/",
                           "riwayah": mine[0].get("riwayah"), "lineage": mine[0]["lineage"], "author": "Quran.ws",
                           "attribution": attribution, "licenses": f"{HOST}/{version}/LICENSES.md",
                           "kinds": kinds, "zips": zips, "files": records})
        staged[f"{style}/manifest.json"] = manifest
        index.append({"mushaf": style, "lineage": mine[0]["lineage"], "kinds": kinds, "files": len(records),
                      "bytes": sum(r["bytes"] for r in records), "manifest": f"{style}/manifest.json",
                      "sha256": digest(manifest)})
    staged[f"quran-assets-{version}.zip"] = Path(source).read_bytes()
    beside = [{"file": k, "bytes": len(d), "sha256": digest(d)} for k, d in sorted(staged.items())
              if k.split("/")[0] not in mushafs]
    staged["manifest.json"] = pretty({"version": version, "base": f"{HOST}/{version}/", "release": {
        "zip": f"quran-assets-{version}.zip", "sha256": digest(Path(source).read_bytes())},
        "kinds": KINDS, "mushafs": index, "files": beside})

    # the count and size check: every drawing of the zip is staged once, under its mushaf, unchanged
    drawn = [n for n in package if n.startswith("assets/")]
    assert sum(len(v) for v in mushafs.values()) == len(drawn)
    assert all(staged[n] == d for n, d in package.items() if n in staged)
    left = sorted(n for n in package if not n.startswith("assets/") and n not in staged)
    assert left == ["frame.js", "index.d.ts", "index.js", "package.json"], left
    assert all(digest(staged[f"{s}/{r['file']}"]) == digest(package[f"assets/{r['kind']}/{s}/{r['file'].split('/', 1)[1]}"])
               for s, records in mushafs.items() for r in records)

    root = Path(out) / version
    assert not root.exists(), f"{root} is there already"
    rows = []
    for key in sorted(staged):
        path = root / key
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(staged[key])
        rows.append(f"{key}\t{len(staged[key])}\t{digest(staged[key])}\n")
    Path(out, f"{version}.files.tsv").write_text("".join(rows))
    print(f"release zip: {len(package)} files, {sum(map(len, package.values())):,} bytes")
    print(f"staged: {len(staged)} objects, {sum(map(len, staged.values())):,} bytes")
    print(f"  by mushaf: {len(drawn)} files of {len(mushafs)} ids, {sum(len(package[n]) for n in drawn):,} bytes")
    for suffix, n in sorted(collections.Counter(k.rsplit('.', 1)[-1] for k in staged).items()):
        print(f"  .{suffix}: {n}, {sum(len(d) for k, d in staged.items() if k.endswith('.' + suffix)):,} bytes")


if __name__ == "__main__":
    main(*sys.argv[1:4])
