"""Where a set prints a label's lines differently from the set the vectors come from (qa/positions)."""
import json
import xml.etree.ElementTree as ET

import numpy as np

from qa import ROOT
from qa.frame import path

DATA = json.loads((ROOT / "qa/positions/saktah-69-28.json").read_text())
T = np.linspace(0, 1, 33)[:, None]


def test_saktah_69_28_lines():
    """Each line lies inside its cut, and the moved lines stand where the print's were measured."""
    root = ET.parse(ROOT / "assets" / DATA["label"]).getroot()
    lines = [[] for _ in range(3)]
    for element in root.iter("{http://www.w3.org/2000/svg}path"):
        for segments, _closed in path.read(element.get("d")):
            curves = [np.array(s if len(s) == 4 else (s[0], s[0], s[-1], s[-1]), float) for s in segments]   # a straight piece has two points
            y = np.concatenate([((1 - T) ** 3 * p[0] + 3 * T * (1 - T) ** 2 * p[1] + 3 * T ** 2 * (1 - T) * p[2] + T ** 3 * p[3])[:, 1]
                                for p in curves])
            line = int(np.searchsorted(DATA["cuts_pt"], y.mean())) - 1
            assert DATA["cuts_pt"][line] <= y.min() and y.max() <= DATA["cuts_pt"][line + 1], "a cut runs through ink"
            lines[line].append(y.min())
    tops = [min(found) + move for found, move in zip(lines, DATA["dy_pt"])]
    assert np.allclose([top - tops[2] for top in tops], DATA["print_top_pt"], atol=0.15)
    assert DATA["mushafs"] == ["hafs-kfgqpc-1442-juz-29", "hafs-kfgqpc-1440-quarter-yasin"]
