"""The package that `qa dist` builds, used the way an app uses it."""
import json
import shutil
import subprocess

import pytest

from qa import ROOT
from qa.common import dist

SCRIPT = """
import { existsSync, readFileSync } from "node:fs";
import { fileURLToPath, pathToFileURL } from "node:url";
const assets = await import(pathToFileURL(process.argv[1]).href);
globalThis.fetch = async (href) => {
  const path = fileURLToPath(href);
  return { ok: existsSync(path), status: 404, text: async () => readFileSync(path, "utf8"), json: async () => JSON.parse(readFileSync(path, "utf8")) };
};
const seen = {};
for (const frame of assets.ofType("page-frames")) {
  const labels = frame.slices.plaque ? ["surah-name", "page-number"] : [];
  const svg = await assets.frameMarkup(frame.id, { width: 800, height: 1200, labels });
  seen[frame.id] = { size: svg.length, slots: assets.frameLayout(frame.id, { width: 800, height: 1200, labels }).slots.map((s) => s.role) };
}
for (const frame of assets.ofType("margin-frames")) {
  const options = { width: 34.4, words: [22, 18], ends: 2 };
  const svg = await assets.frameMarkup(frame.id, options);
  seen[frame.id] = { size: svg.length, slots: assets.frameLayout(frame.id, options).slots.map((s) => s.role) };
}
for (const asset of assets.assets) if (!existsSync(fileURLToPath(assets.url(asset)))) throw new Error(`missing ${asset.id}`);
for (const set of assets.labelSets) {
  const labels = await assets.labels(set);
  seen[set.id] = labels.length;
  for (const label of labels) if (!existsSync(fileURLToPath(label.url))) throw new Error(`missing ${set.id}/${label.file}`);
}
for (const [old, style] of Object.entries(assets.aliases)) {
  for (const a of assets.assets.filter((x) => x.style === style)) {
    if (assets.get(a.type, old, a.form) !== a || assets.url(a.id.replace(style, old)) !== assets.url(a)) throw new Error(`old id of ${a.id}`);
  }
  for (const set of assets.labelSets.filter((x) => x.style === style)) {
    if (assets.labelSet(set.type, old) !== set) throw new Error(`old id of ${set.id}`);
  }
}
console.log(JSON.stringify(seen));
"""


@pytest.mark.skipif(not shutil.which("node"), reason="needs node")
def test_an_app_can_use_the_package(tmp_path, monkeypatch):
    monkeypatch.setattr(dist, "DIST", tmp_path)
    monkeypatch.setattr(dist, "fontbuild", lambda *args, **kwargs: None)       # the font has its own tests
    dist.main()
    found = subprocess.run(["node", "--input-type=module", "-e", SCRIPT, str(tmp_path / "index.js")],
                           capture_output=True, text=True, check=False)
    assert not found.returncode, found.stderr
    seen = json.loads(found.stdout)
    catalog = json.loads((ROOT / "catalog.json").read_text())
    frames = [asset for asset in catalog["assets"] if asset["type"] in ("page-frames", "margin-frames")]
    assert {frame["id"] for frame in frames} | {labels["id"] for labels in catalog["label_sets"]} == set(seen)
    for frame in frames:
        margin = frame["type"] == "margin-frames"
        wanted = ["margin-mark"] if margin else ["text-area", "surah-name", "page-number"] if "plaque" in frame["slices"] else ["text-area"]
        if "text" in frame["slices"].get("run", {}):             # its cartouches are drawn in: their places are always given
            wanted = ["text-area", "surah-name", "juz-name", "page-number"]
        assert seen[frame["id"]]["slots"] == wanted and seen[frame["id"]]["size"] > (4_000 if margin else 50_000)          # only a guard against an empty drawing
