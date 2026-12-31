<div align="center">

<img src=".github/banner.svg" alt="Quran Assets — Pages & Assets, Beta" width="820">

**The ornaments of printed Mushafs as recolourable SVGs: page frames, opening pages, surah headers, margin frames, ayah markers, and the labels around the text.**

</div>

Use it when you design a Quran application or website and need Mushaf ornaments that are ready to use.

> زخارف المصاحف المطبوعة بصيغة SVG قابلة للتلوين: أُطر الصفحات، والصفحات الافتتاحية، وعناوين السور، وزخارف الهوامش، وعلامات الآيات، والكتابات المحيطة بالنص.
>
> استخدمها عندما تصمم تطبيقًا أو موقعًا قرآنيًا وتحتاج إلى زخارف مصحفية جاهزة.

## Mushafs

| Mushaf | Name | Page frame | Margin frame | Surah header | Ayah marker | Opening pages | Title and end pages |
|---|---|:-:|:-:|:-:|:-:|:-:|:-:|
| Hafs 'an 'Asim, 1441H | `hafs-kfgqpc-1441` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Hafs 'an 'Asim (Madinah, juz' Qad Sami'), 1441H | `hafs-kfgqpc-1441-juz-28` | ✓ | ✓ | ✓ | ✓ |  | ✓ |
| Hafs 'an 'Asim, 1405H | `hafs-kfgqpc-1405` | ✓ | ✓ | ✓ | ✓ | ✓ |  |
| Hafs 'an 'Asim, 1405H, coloured print | `hafs-kfgqpc-1405-coloured` |  | ✓ | ✓ | ✓ | ✓ |  |
| Hafs 'an 'Asim, 1405H, green print | `hafs-kfgqpc-1405-green` | ✓ | ✓ | ✓ | ✓ |  |  |
| Hafs 'an 'Asim (premium), 1414H | `hafs-kfgqpc-1414` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Hafs 'an 'Asim (large), 1440H | `hafs-kfgqpc-1440-large` | ✓ | ✓ | ✓ | ✓ |  |  |
| Hafs 'an 'Asim (Madinah, rub' Yasin), 1440H | `hafs-kfgqpc-1440-quarter-yasin` | ✓ | ✓ | ✓ | ✓ |  | ✓ |
| Hafs 'an 'Asim (Madinah, juz' Tabarak), 1442H | `hafs-kfgqpc-1442-juz-29` | ✓ | ✓ | ✓ | ✓ |  | ✓ |
| Hafs 'an 'Asim (premium), 1443H | `hafs-kfgqpc-1443-premium` | ✓ | ✓ | ✓ | ✓ |  |  |
| al-Duri 'an Abi 'Amr, 1443H | `duri-kfgqpc-1443` | ✓ | ✓ | ✓ | ✓ |  |  |
| Qalun 'an Nafi', 1441H | `qalun-kfgqpc-1441` | ✓ | ✓ | ✓ | ✓ |  |  |
| Shu'bah 'an 'Asim, 1442H | `shubah-kfgqpc-1442` | ✓ | ✓ | ✓ | ✓ |  |  |
| al-Susi 'an Abi 'Amr, 1437H | `susi-kfgqpc-1437` | ✓ | ✓ | ✓ | ✓ |  |  |
| Warsh 'an Nafi', 1440H | `warsh-kfgqpc-1440` | ✓ | ✓ | ✓ | ✓ |  |  |

Labels (surah names, ayah numbers, basmalahs, page heads) are there for `hafs-kfgqpc-1441`, and ayah numbers and basmalahs for `hafs-kfgqpc-1405`. The ayah marker of `hafs-kfgqpc-1405` has eight more forms, drawn in black. There are also 47 ayah markers from Arabic fonts.

Every coloured drawing comes in four variants: `color`, `grey`, `mono` (one ink) and `line` (outlines only).

## Get the files

Download the package from the [latest release](https://github.com/quran-ws/quran-assets/releases/latest) and unzip it into a folder named `quran-assets`.

Single files, and a zip for each mushaf, are also on the CDN: [docs/CDN.md](docs/CDN.md).

## Example

Draw a page frame at the size you need. Change `mushaf` to any name in the table. Open the page from a web server.

```html
<div id="page" style="max-width: 420px"></div>
<script type="module">
  import { get, frame, url } from './quran-assets/index.js'

  const mushaf = 'hafs-kfgqpc-1441'
  const page = document.querySelector('#page')
  page.append(await frame(get('page-frames', mushaf), { width: 210, height: 297 }))

  const header = new Image()
  header.src = url(get('surah-headers', mushaf), 'color')
  header.style.width = '100%'
  page.append(header)
</script>
```

## More

- [Using the assets](docs/USAGE.md): recolouring, slots for text, frames at any size
- [Format](docs/CONVENTIONS.md)
- [How each drawing was made](docs/METHOD.md)

## Licence

Every asset has its own licence in [`catalog.json`](catalog.json). The King Fahd Glorious Qur'an Printing Complex permits all use of the Mushaf ornaments except printing inside Saudi Arabia. Font markers are under OFL-1.1, except for 7 whose terms are not confirmed; those are not in the package.
