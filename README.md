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
| Hafs 'an 'Asim, 1441H | `hafs-kfqc-1441` | ✓ | ✓ | ✓ | ✓ | ✓ | ✓ |
| Hafs 'an 'Asim (premium), 1414H | `hafs-kfqc-1414` | ✓ | ✓ | ✓ | ✓ |  |  |
| Hafs 'an 'Asim (large), 1440H | `hafs-kfqc-1440-large` | ✓ | ✓ | ✓ | ✓ |  |  |
| Hafs 'an 'Asim (premium), 1443H | `hafs-kfqc-1443-premium` | ✓ | ✓ | ✓ | ✓ |  |  |
| al-Duri 'an Abi 'Amr, 1443H | `douri-kfqc-1443` | ✓ | ✓ | ✓ | ✓ |  |  |
| Qalun 'an Nafi', 1441H | `qalon-kfqc-1441` | ✓ | ✓ | ✓ | ✓ |  |  |
| Shu'bah 'an 'Asim, 1442H | `shubah-kfqc-1442` | ✓ | ✓ | ✓ | ✓ |  |  |
| al-Susi 'an Abi 'Amr, 1437H | `sousi-kfqc-1437` | ✓ | ✓ | ✓ | ✓ |  |  |
| Warsh 'an Nafi', 1440H | `warsh-kfqc-1440` | ✓ | ✓ | ✓ | ✓ |  |  |

Labels (surah names, ayah numbers, basmalahs, page heads) are there for `hafs-kfqc-1441`. There are also 47 ayah markers from Arabic fonts.

Every coloured drawing comes in four variants: `color`, `grey`, `mono` (one ink) and `line` (outlines only).

## Get the files

Download the package from the [latest release](https://github.com/quran-ws/quran-assets/releases/latest) and unzip it into a folder named `quran-assets`.

## Example

Draw a page frame at the size you need. Change `mushaf` to any name in the table. Open the page from a web server.

```html
<div id="page" style="max-width: 420px"></div>
<script type="module">
  import { get, frame, url } from './quran-assets/index.js'

  const mushaf = 'hafs-kfqc-1441'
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
