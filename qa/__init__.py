"""`qa` — the quran-assets toolchain.

One CLI for every lineage (see docs/PLAN.md): `python -m qa build|catalog|optimize|
preview|demo|quality|validate|dist`. Scan-derived stages live in `qa.scan`, everything
that works on the finished assets in `qa.common`.
"""
import json
import os
import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PKG = Path(__file__).resolve().parent
JOBS_DIR = PKG / "jobs"
SOURCES = Path(os.environ.get("QA_SOURCES_DIR", ROOT / "sources"))  # mushaf PDFs, not committed

# `<type>` in assets/<type>/<style> for each job's asset name, and back.
TYPE_DIR = {"surah-header": "surah-headers", "page-frame": "page-frames", "margin-frame": "margin-frames", "ayah-marker": "ayah-markers", "opening-frame": "opening-frames",
            "title-page": "title-pages", "cover": "covers", "end-piece": "end-pieces", "back-matter": "back-matter",
            "sided-page-number-frame": "sided-page-number-frames", "page-number-frame": "page-number-frames"}
ASSET_OF_TYPE = {v: k for k, v in TYPE_DIR.items()}

# One naming standard for every asset, both lineages: `<lineage>-<name>`. The two lineages
# name things differently -- a mushaf id (`qalun`) for a scan asset, a design number and a
# weight (`003-regular`) for a font one -- and the prefix is what makes those one vocabulary
# instead of two sitting side by side in assets/ayah-markers/. Applied to every type, so a
# mushaf's header, frame and marker still share a style id. See docs/CONVENTIONS.md.
# A mushaf whose year is known has the name every Quran.ws project gives it,
# `<riwayah>-kfgqpc-<year>` (`hafs-kfgqpc-1441`), without a prefix.
MUSHAF_YEAR = re.compile(r"[a-z]+-kfgqpc-1[34]\d\d(?:-|$)")
LINEAGE_PREFIX = {"scan": "mushaf", "font": "font"}


def style_id(lineage, name):
    """`("scan", "hafs-kfgqpc-1441") -> "hafs-kfgqpc-1441"`; a mushaf without a year gets the prefix, `mushaf-<name>`; `("font", "003-regular") -> "font-003-regular"`."""
    return name if lineage == "scan" and MUSHAF_YEAR.match(name) else f"{LINEAGE_PREFIX[lineage]}-{name}"


def split_style(style):
    """The inverse: `"qalun-kfgqpc-1441" -> ("scan", "qalun-kfgqpc-1441")`. Raises on an unprefixed id."""
    if MUSHAF_YEAR.match(style):
        return "scan", style
    prefix, _, name = style.partition("-")
    for lineage, known in LINEAGE_PREFIX.items():
        if prefix == known and name:
            return lineage, name
    raise ValueError(f"style {style!r} does not follow <lineage>-<name>")


def load_jobs():
    """Merge qa/jobs/<type>.json into one config: {asset_types: {...}, jobs: [...]}.

    One file per asset type keeps a contributor's diff to the type they are adding.
    """
    asset_types, jobs = {}, []
    for path in sorted(JOBS_DIR.glob("*.json")):
        cfg = json.loads(path.read_text())
        asset = cfg["asset"]
        asset_types[asset] = cfg["defaults"]
        for job in cfg["jobs"]:
            jobs.append({"asset": asset, **job})
    return {"asset_types": asset_types, "jobs": jobs}


def git_rev() -> str:
    try:
        return subprocess.check_output(["git", "-C", str(ROOT), "rev-parse", "--short", "HEAD"], stderr=subprocess.DEVNULL).decode().strip()
    except Exception:
        return "uncommitted"
