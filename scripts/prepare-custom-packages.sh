#!/bin/sh
set -eu

if [ "$#" -ne 1 ]; then
  echo "Usage: $0 <immortalwrt-source-dir>" >&2
  exit 1
fi

SOURCE_DIR="$1"
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" && pwd)"
REPO_ROOT="$(CDPATH= cd -- "$SCRIPT_DIR/.." && pwd)"

OVERRIDE_MOSDNS_REPO="${MOSDNS_REPO:-}"
OVERRIDE_MOSDNS_COMMIT="${MOSDNS_COMMIT:-}"

# shellcheck source=../sources.env
. "$REPO_ROOT/sources.env"

if [ -n "$OVERRIDE_MOSDNS_REPO" ]; then
  MOSDNS_REPO="$OVERRIDE_MOSDNS_REPO"
fi
if [ -n "$OVERRIDE_MOSDNS_COMMIT" ]; then
  MOSDNS_COMMIT="$OVERRIDE_MOSDNS_COMMIT"
fi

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

clone_pinned() {
  repository="$1"
  revision="$2"
  destination="$3"

  if [ -e "$destination" ]; then
    echo "prepare-custom-packages: $destination already exists" >&2
    exit 1
  fi
  git init "$destination"
  git -C "$destination" remote add origin "$repository"
  git -C "$destination" fetch --depth 1 --filter=blob:none origin "$revision"
  git -C "$destination" checkout --detach FETCH_HEAD
  if [ "$(git -C "$destination" rev-parse HEAD)" != "$revision" ]; then
    echo "prepare-custom-packages: unexpected revision in $destination" >&2
    exit 1
  fi
}

check_sha "mosdns" "$MOSDNS_COMMIT"

if [ ! -d "$SOURCE_DIR/feeds/packages" ]; then
  echo "prepare-custom-packages: install official feeds before running this script" >&2
  exit 1
fi

# Drop ImmortalWrt's upstream mosdns package so sbwml/luci-app-mosdns provides
# both the binary (without a conflicting /etc/init.d/mosdns) and the LuCI app.
feed_mosdns_link="$SOURCE_DIR/package/feeds/packages/mosdns"
if [ -L "$feed_mosdns_link" ]; then
  unlink "$feed_mosdns_link"
elif [ -e "$feed_mosdns_link" ]; then
  echo "prepare-custom-packages: $feed_mosdns_link exists but is not a symlink" >&2
  exit 1
fi
rm -rf "$SOURCE_DIR/feeds/packages/net/mosdns"

mkdir -p "$SOURCE_DIR/package/custom"
clone_pinned "$MOSDNS_REPO" "$MOSDNS_COMMIT" "$SOURCE_DIR/package/custom/mosdns"

for req in \
  "$SOURCE_DIR/package/custom/mosdns/mosdns/Makefile" \
  "$SOURCE_DIR/package/custom/mosdns/luci-app-mosdns/Makefile" \
  "$SOURCE_DIR/package/custom/mosdns/geo2txt/Makefile"; do
  if [ ! -f "$req" ]; then
    echo "prepare-custom-packages: missing expected file $req" >&2
    exit 1
  fi
done

echo "Prepared custom mosdns packages at $SOURCE_DIR/package/custom/mosdns ($MOSDNS_COMMIT)"
