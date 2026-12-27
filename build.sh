#!/usr/bin/env bash
set -euo pipefail

if [ "$#" -lt 1 ] || [ "$#" -gt 2 ]; then
  echo "Usage: $0 <immortalwrt-source-dir> [jobs]" >&2
  exit 1
fi

SOURCE_DIR="$1"
JOBS="${2:-$(nproc)}"

cd "$SOURCE_DIR"

echo "=== Downloading sources ==="
make download -j8
find dl -size -1024c -exec ls -l {} + || true

echo "=== Building firmware with -j${JOBS} ==="
if ! make -j"${JOBS}"; then
  echo "=== Parallel build failed; retrying with -j1 V=s for diagnostics ===" >&2
  make -j1 V=s
fi
