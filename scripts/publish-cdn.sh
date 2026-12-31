#!/usr/bin/env bash
# Publish one release of quran-assets to cdn.quran.ws/assets/<version>/.
#
#   scripts/publish-cdn.sh v0.2.0 --stage-only          # dry run: fetch, check, stage, upload nothing
#   scripts/publish-cdn.sh v0.2.0                       # the same, then upload
#   scripts/publish-cdn.sh v0.2.0 --zip FILE --stage-only
#
# The release zip is the only source: never a working tree. A version folder is written once.
# Needs: curl, jq, python3; gh unless --zip is given. Credentials: see scripts/cdn-put.sh.
set -euo pipefail
cd "$(dirname "$0")/.."

VERSION="${1:?usage: publish-cdn.sh <version> [--zip FILE] [--stage-only]}"; shift
ZIP=""; STAGE_ONLY=0
while [ $# -gt 0 ]; do
  case "$1" in
    --zip) ZIP="${2:?--zip needs a file}"; shift ;;
    --stage-only) STAGE_ONLY=1 ;;
    *) echo "unknown flag: $1" >&2; exit 2 ;;
  esac
  shift
done

# shellcheck source=scripts/cdn-put.sh
. scripts/cdn-put.sh

FAMILY=assets
PREFIX="$FAMILY/$VERSION"
OUT=dist-cdn
STAGE="$OUT/$VERSION"

if [ -z "$ZIP" ]; then
  mkdir -p "$OUT/release"
  gh release download "$VERSION" --repo quran-ws/quran-assets --clobber -D "$OUT/release" -p "quran-assets-$VERSION.zip"
  ZIP="$OUT/release/quran-assets-$VERSION.zip"
  want=$(gh release view "$VERSION" --repo quran-ws/quran-assets --json assets \
         --jq ".assets[] | select(.name == \"quran-assets-$VERSION.zip\") | .digest")
  [ "$want" = "sha256:$(sha256 "$ZIP")" ] || { echo "sha256 mismatch: release says $want" >&2; exit 1; }
fi

rm -rf "$STAGE" "$OUT/$VERSION.files.tsv"
python3 scripts/cdn_stage.py "$ZIP" "$VERSION" "$OUT"
[ "$STAGE_ONLY" = 1 ] && { echo "== dry run, nothing uploaded: $STAGE"; exit 0; }

cdn_init
cdn_guard "$PREFIX" || exit 1
echo "== uploading to https://$CDN_HOST/$PREFIX"
export PREFIX STAGE
# The manifests go last: a half-finished upload is not announced, and can be run again.
# shellcheck disable=SC2016
cut -f1 "$OUT/$VERSION.files.tsv" | grep -vE '^([^/]+/)?manifest\.json$' |
  xargs -P 16 -I{} bash -c 'cdn_put "$PREFIX/{}" "$STAGE/{}"'
cut -f1 "$OUT/$VERSION.files.tsv" | grep -E '^[^/]+/manifest\.json$' |
  xargs -P 16 -I{} bash -c 'cdn_put "$PREFIX/{}" "$STAGE/{}" "public, max-age=300"'
cdn_put "$PREFIX/manifest.json" "$STAGE/manifest.json" "public, max-age=300"
cdn_latest "$FAMILY" "$VERSION"
echo "== published https://$CDN_HOST/$PREFIX/manifest.json"
