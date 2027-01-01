# Changelog

## Unreleased

### Added

- Frames for page numbers that show the side of the page (أطر لأرقام الصفحات تدل على اتجاه الصفحة): the type
  `sided-page-number-frames`, composed from the ayah markers of eight prints, with a right and a left drawing in
  `color`, `grey`, `mono` and `line`. Not printed forms.

## 0.3.0

### Added

- Three small books: `hafs-kfgqpc-1442-juz-29`, `hafs-kfgqpc-1441-juz-28` and
  `hafs-kfgqpc-1440-quarter-yasin`, with their surah headers, frames, ayah markers, title pages and end
  pieces. Their surah and juz names come in a later release.
- Forms of the same books, each as printed:
  - `page-frames/hafs-kfgqpc-1440-quarter-yasin/juz-30`: the head of the juz' 30 pages with one surah name,
    with its own middle knot (`mid.svg`).
  - `page-frames/hafs-kfgqpc-1440-quarter-yasin/long`: the head whose surah place holds two or three names,
    its two places set as far from the flower as the print sets them.
  - `surah-headers/hafs-kfgqpc-1440-quarter-yasin/first`: the heading of Ya Sin, the first of that book.
  - `margin-frames/hafs-kfgqpc-1440-quarter-yasin/sajdah`: the shorter sajdah mark.
  - `margin-frames/hafs-kfgqpc-1442-juz-29/saktah-note` and `.../hafs-kfgqpc-1440-quarter-yasin/saktah-note`:
    the boxed note of a saktah. A juz' or hizb mark with a finial at both ends is the margin frame with
    `ends: 2`; in these books the print is its exact mirror.
- The back matter of `hafs-kfgqpc-1414` and of the quarter of Ya Sin, and the Complex's line on the title
  pages of the three small books.
- `python -m qa validate` measures that the lines go on across every seam of a frame or heading.
- The files of each release on `cdn.quran.ws/assets/<version>/`, by mushaf and kind, with manifests and
  zips. See [docs/CDN.md](docs/CDN.md). `scripts/publish-cdn.sh` publishes them.

### Corrected

- `hafs-kfgqpc-1441` back matter: the title of the index is redrawn from the print with smooth edges
  (`color.svg`, `grey.svg`, `line.svg`, `mono.svg`, `meta.json` and `slices/title-index.svg`). This
  corrects 0.2.0.

### Changed

- `hafs-kfgqpc-1414` title pages now have the Complex's two lines: the pages `color`, `grey`, `line`
  and `mono` (with `-2` and `-3`) and `meta.json` changed, and `slices/title-complex.svg` is new.

Every other file of 0.2.0 under `assets/` and `fonts/` is byte for byte the same.

### Fixed

- The list under "Corrected" in 0.2.0 showed two notes as one.

## 0.2.0

### Names changed (old folder paths break)

Mushaf ids now have the standard form `<riwayah>-kfgqpc-<year>[-word]`: `kfqc` is now `kfgqpc`,
`qalon` is `qalun`, `douri` is `duri` and `sousi` is `susi`. Folders, ids, `data-style` and
`data-mushaf`, metadata, the catalog and the package all use the new names. The drawings did not
change with the names.

The package resolves the old style ids in this version. Folder paths, asset URLs, sprite symbol ids
and CSS selectors on `data-` attributes must use the new names. The table is in
[docs/CONVENTIONS.md](docs/CONVENTIONS.md#names-before-020), and as data in `aliases.json`.
Version 0.1.0 and its CDN folder stay as they are.

### Corrected

- `hafs-kfgqpc-1441` margin frame: the closing cap was 0.9 % wider against its height than in the
  source. It now has the source's proportion. This corrects 0.1.0.
- `hafs-kfgqpc-1414` page frame: redrawn. Its slices `edge.svg` and `joint.svg` are gone.
- `hafs-kfgqpc-1414` surah header, margin frame and ayah marker: redrawn. The marker has its printed
  pale tint, as part `tint`.
- `hafs-kfgqpc-1441` margin numbers: in hizb 30, juz 20 and juz 30 the zero stands lower than in the other
  numbers. `number_slots` now says so in `digit_offsets`. Without it 0.1.0 sets these three zeros 0.7 to 0.9 pt
  too high. No drawing changed.

### Added

- `hafs-kfgqpc-1405`, with its coloured and green prints and the line variants of the marker.
- `hafs-kfgqpc-1414`: opening frames, title pages and end piece.

The side writing (page heads, page numbers, margin words) and the surah names of the 1405 and 1414
mushafs come in a later release.

The index tables of the 1405 and 1414 mushafs and the Complex's two lines on the 1414 title page come
in a later release too; that panel of the title page is empty.
