#!/usr/bin/env python3
"""Verify installed packages in built Phicomm K2P manifest."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

REQUIRED_INSTALLED = (
    "luci",
    "luci-i18n-base-zh-cn",
    "wpad-mbedtls",
    "usteer",
    "luci-app-usteer",
    "luci-app-wol",
    "etherwake",
    "kmod-nft-bridge",
)

FORBIDDEN_INSTALLED = (
    "bridger",
    "wpad-openssl",
    "wpad-basic-mbedtls",
    "wpad-basic-openssl",
    "umdns",
    "dawn",
    "luci-app-dawn",
    "mosdns",
    "luci-app-openclash",
    "tailscale",
)


def parse_manifest(text: str) -> set[str]:
    pkgs: set[str] = set()
    for line in text.splitlines():
        line = line.strip()
        if not line:
            continue
        pkgs.add(line.split()[0])
    return pkgs


def verify_manifest(text: str) -> list[str]:
    pkgs = parse_manifest(text)
    errors: list[str] = []
    for req in REQUIRED_INSTALLED:
        if req not in pkgs:
            errors.append(f"Missing required package in manifest: {req}")
    for bad in FORBIDDEN_INSTALLED:
        if bad in pkgs:
            errors.append(f"Forbidden package present in manifest: {bad}")
    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", required=True, type=Path)
    args = parser.parse_args()

    errors = verify_manifest(args.manifest.read_text(encoding="utf-8"))
    if errors:
        print("K2P manifest verification FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print("K2P manifest verification PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
