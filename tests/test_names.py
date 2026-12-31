"""Mushafs have the standard names, `<riwayah>-kfgqpc-<year>[-word]`; the old spellings are left only
where they are quoted: the table of old names, the changelog, and names of source files and addresses."""
import json
import re
import subprocess

from qa import ROOT

# the old riwayah and publisher spellings, and the plain names of the six prints that now have a year
OLD = re.compile(r"(?<![A-Za-z])(kfqc|qalon|douri|sousi)(?![a-z])"
                 r"|\bhafs-(jaib|juz-qad-sami|juz-tabarak|rub-yasin|standard-blue|wasat)\b")
QUOTED = re.compile(r"""(?:https?:)?//[^\s"'<>)`|]+|\b(?:qalon|douri|sousi)(?:-\d)?\.pdf\b"""
                    r"""|\bquran-(?:qalon|douri|sousi)\b|\bdouri-HD\b|\buthmanic-(?:douri|sousi)-v\d+\b""")
TABLE = re.compile(r"<!-- old names -->.*?<!-- /old names -->", re.S)
ALLOWED = {"CHANGELOG.md", "qa/aliases.json", "tests/test_names.py"}


def tracked():
    out = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT,
                         capture_output=True, check=True).stdout.decode()
    return [name for name in out.split("\0") if name and (ROOT / name).is_file()]


def test_no_old_spelling_is_left():
    found = []
    for name in tracked():
        if name in ALLOWED:
            continue
        if OLD.search(name):
            found.append(name)
        if name.endswith((".png", ".jpg", ".ttf", ".woff2", ".otf", ".pdf")):
            continue
        text = (ROOT / name).read_text(errors="replace")
        match = OLD.search(QUOTED.sub("", TABLE.sub("", text)))
        if match:
            found.append(f"{name}: {match[0]}")
    assert not found


def test_the_table_of_old_names_is_the_one_in_the_package():
    table = TABLE.search((ROOT / "docs/CONVENTIONS.md").read_text())[0]
    rows = dict(re.findall(r"^\| `([^`]+)` \| `([^`]+)` \|$", table, re.M))
    assert rows == json.loads((ROOT / "qa/aliases.json").read_text())
    for new in rows.values():
        assert (ROOT / "assets/ayah-markers" / new).is_dir() or list((ROOT / "assets").glob(f"*/{new}")), new
