# cdn.quran.ws/assets

Each release of quran-assets is also served file by file from the CDN, with CORS:

```
https://cdn.quran.ws/assets/latest.json
https://cdn.quran.ws/assets/<version>/manifest.json
https://cdn.quran.ws/assets/<version>/<mushaf id>/manifest.json
https://cdn.quran.ws/assets/<version>/<mushaf id>/<kind>/<file>
https://cdn.quran.ws/assets/<version>/<mushaf id>/<mushaf id>.zip
https://cdn.quran.ws/assets/<version>/<mushaf id>/<kind>.zip
https://cdn.quran.ws/assets/<version>/quran-assets-<version>.zip
https://cdn.quran.ws/assets/<version>/catalog.json
```

`aliases.json`, `LICENSE.md`, `LICENSES.md`, `sprites/` and `fonts/` are beside `catalog.json`.
The file `assets/<kind>/<mushaf id>/<file>` of the package, and of `catalog.json`, is
`<mushaf id>/<kind>/<file>` here. The code of the package (`index.js`, `frame.js`) is only in the zips
of the release.

The kinds, in order: `surah-headers`, `page-frames`, `margin-frames`, `ayah-markers`,
`opening-frames`, `title-pages`, `covers`, `end-pieces`, `back-matter`,
`sided-page-number-frames`, `page-number-frames`, then the label sets
`running-heads`, `page-numbers`, `margin-marks`, `margin-medallions`, `surah-names`, `ayah-numbers`,
`basmalas`, `text-signs`. A mushaf has only some of them. The ids that start with `font-` are the
ayah markers of fonts. They have no zips.

## Manifests

`<mushaf id>/manifest.json` has `mushaf`, `riwayah`, `author`, `attribution`, `kinds`, `zips` and
`files`. Each file has:

| Key | Meaning |
|---|---|
| `kind`, `id` | the kind and the catalog id |
| `form` | the form of a label set, such as `digit`, if it has forms |
| `role` | `drawing`, `slice`, `label`, `index` (`labels.json`) or `meta` |
| `variant` | `color`, `grey`, `mono` or `line` for a drawing, else null |
| `page` | 1, 2 or 3 for opening frames and title pages |
| `file` | the path below the mushaf folder |
| `bytes`, `sha256` | size and digest of the file |
| `size`, `units` | width and height of the SVG viewBox, and the unit when the catalog states it |
| `license` | `id` and `status`; only `confirmed` files are published |

`<version>/manifest.json` lists the mushafs, with the digest of each mushaf manifest, and the files
beside them. `latest.json` names the current version and the address of its manifest.

## Versions

A version folder is written once and served as `immutable`. The manifests and `latest.json` are cached
for five minutes. A new drawing, a correction or a new mushaf is a new release, and a new release is a
new folder with all mushafs in it. Older folders stay.

## Publishing

```
scripts/publish-cdn.sh v0.2.0 --stage-only   # dry run: download, check, stage into dist-cdn/
scripts/publish-cdn.sh v0.2.0                # the same, then upload
```

The only source is the zip of the GitHub release. The script compares its sha256 with the release,
and stops if a licence is not confirmed, if a file holds a local path, or if a count does not match.
It uploads the files first and the manifests last. `scripts/cdn-put.sh` has the content types and the
cache headers, the same as in quran-engine. Objects are stored raw, and the CDN compresses SVG and
JSON for each client.

To add a mushaf or a new set of drawings, add it to the repository and cut a release. The script needs
no change. A new kind must first be added to `KINDS` in `scripts/cdn_stage.py`.
