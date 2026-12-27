#!/usr/bin/env bash
set -euo pipefail

OUTPUT_DIR="${1:-out}"
WORK_DIR="${2:-work}"

SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
REPO_ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)"

# shellcheck source=../sources.env
. "$REPO_ROOT/sources.env"

mkdir -p "$WORK_DIR"
rm -rf "$OUTPUT_DIR"
mkdir -p "$OUTPUT_DIR"

TARBALL="$WORK_DIR/$IMAGEBUILDER_FILENAME"
if [ ! -f "$TARBALL" ]; then
  echo "Downloading $IMAGEBUILDER_URL ..."
  curl -fL --retry 3 --retry-delay 5 -o "$TARBALL" "$IMAGEBUILDER_URL"
fi

echo "Verifying ImageBuilder SHA256..."
printf '%s  %s\n' "$IMAGEBUILDER_SHA256" "$TARBALL" | sha256sum -c -

IB_DIR="$WORK_DIR/ib"
rm -rf "$IB_DIR"
mkdir -p "$IB_DIR"
tar --zstd -xf "$TARBALL" -C "$IB_DIR" --strip-components=1

PACKAGES="$(grep -vE '^\s*(#|$)' "$SCRIPT_DIR/packages.txt" | tr '\n' ' ' | sed 's/  */ /g; s/^ //; s/ $//')"
echo "Building profile=$PROFILE with packages: $PACKAGES"

(
  cd "$IB_DIR"
  make image PROFILE="$PROFILE" PACKAGES="$PACKAGES" EXTRA_IMAGE_NAME="home"
)

BIN_DIR="$IB_DIR/bin/targets/$TARGET"
SYSUPGRADE="$(find "$BIN_DIR" -maxdepth 1 -type f -name "*${PROFILE}-squashfs-sysupgrade.bin" | head -n 1)"
if [ -z "$SYSUPGRADE" ] || [ ! -f "$SYSUPGRADE" ]; then
  echo "ERROR: Missing sysupgrade image in $BIN_DIR" >&2
  exit 1
fi

IMG_BYTES="$(stat -c %s "$SYSUPGRADE")"
echo "Sysupgrade image size: $IMG_BYTES bytes (limit: $MAX_IMAGE_BYTES bytes)"
if [ "$IMG_BYTES" -gt "$MAX_IMAGE_BYTES" ]; then
  echo "ERROR: Image exceeds K2P flash partition limit ($MAX_IMAGE_BYTES bytes)" >&2
  exit 1
fi

MANIFEST="$(find "$BIN_DIR" -maxdepth 1 -type f -name "*.manifest" | head -n 1)"
if [ -z "$MANIFEST" ] || [ ! -f "$MANIFEST" ]; then
  echo "ERROR: Missing package manifest in $BIN_DIR" >&2
  exit 1
fi

python3 "$SCRIPT_DIR/verify-k2p-manifest.py" --manifest "$MANIFEST"

cp -a "$SYSUPGRADE" "$OUTPUT_DIR/"
for extra in "$BIN_DIR"/*"${PROFILE}"-initramfs*.bin "$MANIFEST"; do
  [ -f "$extra" ] && cp -a "$extra" "$OUTPUT_DIR/"
done

cat > "$OUTPUT_DIR/build-manifest.txt" <<EOF
# ImmortalWrt K2P build manifest
release=$IMMORTALWRT_RELEASE
target=$TARGET
profile=$PROFILE
imagebuilder_url=$IMAGEBUILDER_URL
imagebuilder_sha256=$IMAGEBUILDER_SHA256
packages=$PACKAGES
sysupgrade_file=$(basename "$SYSUPGRADE")
sysupgrade_bytes=$IMG_BYTES
EOF

(
  cd "$OUTPUT_DIR"
  find . -maxdepth 1 -type f ! -name 'sha256sums.txt' -printf '%f\n' | sort | xargs sha256sum > sha256sums.txt
)

echo "Exported K2P artifacts to $OUTPUT_DIR:"
ls -lh "$OUTPUT_DIR"
