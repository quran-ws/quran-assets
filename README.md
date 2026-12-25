<div align="center">

<img src=".github/banner.svg" alt="Quran Assets — Pages & Assets, Beta" width="820">

**A library of Mushaf visual elements: surah headers, page frames, margin frames, ayah markers, and the labels around the text, sourced from printed Mushafs and Arabic fonts and provided as recolourable SVGs.**

</div>

Use it when designing a Quran application or website and you need ready-made Mushaf-style visual elements instead of recreating them yourself.

> مكتبة لعناصر المصحف البصرية، مثل عناوين السور، وأُطر الصفحات، وزخارف الهوامش، وعلامات الآيات، مستخرجة من مصاحف مطبوعة وخطوط عربية ومتاحة بصيغة SVG قابلة للتلوين.
>
> استخدمها عندما تصمم تطبيقًا أو موقعًا قرآنيًا وتحتاج عناصر مصحفية جاهزة ومتناسقة بدل إعادة رسمها من الصفر.

| | |
|---|---|
| **Assets** | 83 ornaments: 9 surah headers, 9 page frames, 9 margin frames, 56 ayah markers |
| **Page labels** | 518 outlines: surah, juz and hizb names, page-number digits, margin marks |
| **Page frames** | drawn at any page size, with whole repeats and one scale |
| **Margin frames** | the ornament around a juz, hizb or sajdah mark, drawn to the size of its words |
| **Provenance** | Scan or font recorded in every file |
| **Licence** | 40 of 47 font markers OFL-1.1 · assets from mushafs by permission of the King Fahd Complex, for all use except printing inside Saudi Arabia |

> [!NOTE]
> Every asset carries its own licence and status in `catalog.json`. 40 of the 47 font markers are OFL-1.1 and confirmed. The 36 scan-derived ornaments and the 11 label sets come from mushafs of the King Fahd Glorious Qur'an Printing Complex, which permits all use except printing inside Saudi Arabia. [The full position](https://github.com/quran-ws/docs/blob/main/content/en/licensing.md).

```sh
# not published yet — read from assets/ in the repository
```

## What is in here

| | |
|---|---|
| `assets/` | the SVGs: `surah-headers/`, `page-frames/`, `margin-frames/`, `ayah-markers/`, and the labels: `running-heads/`, `page-numbers/`, `margin-marks/`, `margin-medallions/` |
| `catalog.json` | one entry per asset — the contract every consumer reads |
| `sources/` | the scans and fonts each asset was traced from |
| `qa/` | the audits that keep the catalogue honest |
| `tests/` | the gates that must stay green |
| `docs/` | how to work on this repository, including rebuilding from source |

Issues and pull requests are welcome here. Everything that is not about *changing* this repository is on the site.
