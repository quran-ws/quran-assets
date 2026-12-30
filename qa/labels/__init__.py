"""Page labels: the words and numbers that a mushaf prints outside the Quran text.

Running heads (surah, juz and hizb names), page-number digits, margin marks and the medallions
behind them; and the written parts of the text block: the surah name above a surah, the figures of
the ayah markers, the basmala between surahs and the signs that are ornaments. All are the
publisher's own outlines, taken from its Illustrator page files or from quran-ws/quran-svg, which
holds the same files converted to SVG.
`assets/<type>/<style>/labels.json` lists the files of one set and says where each label came
from. `check` cuts every label out of its page file again and compares.
"""
TYPES = ("running-heads", "page-numbers", "margin-marks", "margin-medallions",
         "surah-names", "ayah-numbers", "basmalas", "text-signs")
