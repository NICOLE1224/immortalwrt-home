#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
  echo "Usage: $0 <immortalwrt-source-dir>" >&2
  exit 1
fi

SOURCE_DIR="$1"
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
REPO_ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)"

# shellcheck source=../sources.env
. "$REPO_ROOT/sources.env"

check_sha() {
  name="$1"
  sha="$2"
  case "$sha" in
    *[!0-9a-f]*|"")
      echo "Invalid commit SHA for $name: $sha" >&2
      exit 1
      ;;
  esac
  if [ "${#sha}" -ne 40 ]; then
    echo "Expected 40-char SHA for $name, got: $sha" >&2
    exit 1
  fi
}

check_sha "packages" "$FEED_PACKAGES_COMMIT"
check_sha "luci" "$FEED_LUCI_COMMIT"
check_sha "routing" "$FEED_ROUTING_COMMIT"
check_sha "telephony" "$FEED_TELEPHONY_COMMIT"
check_sha "video" "$FEED_VIDEO_COMMIT"

mkdir -p "$SOURCE_DIR"
cat > "$SOURCE_DIR/feeds.conf" <<EOF
src-git packages ${FEED_PACKAGES_REPO}^${FEED_PACKAGES_COMMIT}
src-git luci ${FEED_LUCI_REPO}^${FEED_LUCI_COMMIT}
src-git routing ${FEED_ROUTING_REPO}^${FEED_ROUTING_COMMIT}
src-git telephony ${FEED_TELEPHONY_REPO}^${FEED_TELEPHONY_COMMIT}
src-git video ${FEED_VIDEO_REPO}^${FEED_VIDEO_COMMIT}
EOF

echo "Wrote pinned feeds.conf to $SOURCE_DIR/feeds.conf"
