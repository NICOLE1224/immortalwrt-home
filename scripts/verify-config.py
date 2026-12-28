#!/usr/bin/env python3
"""Verify resolved ImmortalWrt .config after `make defconfig`."""
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

from configure import (
    BOARD,
    DEVICE_EXTRA_PACKAGES,
    EXCLUDED_PACKAGES,
    SHARED_BASE_PACKAGES,
    SUPPORTED_DEVICES,
    TARGET,
    resolve_devices,
)


def parse_config(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        if line.startswith("# ") and line.endswith(" is not set"):
            key = line[2 : -len(" is not set")].strip()
            values[key] = "n"
        elif "=" in line and not line.startswith("#"):
            key, val = line.split("=", 1)
            values[key.strip()] = val.strip()
    return values


def verify_config(config_text: str, device_arg: str) -> list[str]:
    selected = resolve_devices(device_arg)
    cfg = parse_config(config_text)
    errors: list[str] = []

    required_flags = {
        f"CONFIG_TARGET_{TARGET}": "y",
        f"CONFIG_TARGET_{BOARD}": "y",
        "CONFIG_TARGET_MULTI_PROFILE": "y",
        "CONFIG_TARGET_PER_DEVICE_ROOTFS": "y",
        "CONFIG_IB": "n",
        "CONFIG_JSON_OVERVIEW_IMAGE_INFO": "y",
    }
    for key, expected in required_flags.items():
        if cfg.get(key) != expected:
            errors.append(f"Expected {key}={expected}, got {cfg.get(key)!r}")

    for dev in SUPPORTED_DEVICES:
        dev_key = f"CONFIG_TARGET_DEVICE_{BOARD}_DEVICE_{dev}"
        pkg_key = f"CONFIG_TARGET_DEVICE_PACKAGES_{BOARD}_DEVICE_{dev}"
        if dev in selected:
            if cfg.get(dev_key) != "y":
                errors.append(f"Expected selected device {dev_key}=y, got {cfg.get(dev_key)!r}")
            raw_pkgs = cfg.get(pkg_key, "").strip('"').split()
            for pkg in DEVICE_EXTRA_PACKAGES[dev]:
                if pkg not in raw_pkgs:
                    errors.append(f"Missing {pkg} in {pkg_key}")
            if dev == "nokia_ea0326gmp":
                for forbidden in DEVICE_EXTRA_PACKAGES["cmcc_rax3000m"]:
                    if forbidden in raw_pkgs:
                        errors.append(f"Forbidden RAX3000M package {forbidden} leaked into {pkg_key}")
        else:
            if cfg.get(dev_key) == "y":
                errors.append(f"Unselected device {dev_key} should not be enabled")

    for pkg in SHARED_BASE_PACKAGES:
        key = f"CONFIG_PACKAGE_{pkg}"
        if cfg.get(key) != "y":
            errors.append(f"Required shared package {key} is {cfg.get(key)!r}, expected 'y'")

    # Verify RAX3000M-only extras do not leak into base rootfs (=y) when EA0326GMP is also built.
    ea_selected = "nokia_ea0326gmp" in selected
    for dev in selected:
        for pkg in DEVICE_EXTRA_PACKAGES[dev]:
            key = f"CONFIG_PACKAGE_{pkg}"
            val = cfg.get(key)
            if ea_selected:
                if val != "m":
                    errors.append(
                        f"Per-device package {key} must be 'm' when nokia_ea0326gmp is built, got {val!r}"
                    )
            else:
                if val not in ("m", "y"):
                    errors.append(f"Per-device package {key} must be 'm' or 'y', got {val!r}")

    for pkg in EXCLUDED_PACKAGES:
        key = f"CONFIG_PACKAGE_{pkg}"
        if cfg.get(key) == "y":
            errors.append(f"Excluded package {key} must not be built-in ('y')")

    # Guard against any accidental stray device in filogic getting turned on.
    device_prefix = f"CONFIG_TARGET_DEVICE_{BOARD}_DEVICE_"
    for key, val in cfg.items():
        if key.startswith(device_prefix) and val == "y":
            dev_name = key[len(device_prefix) :]
            if dev_name not in selected:
                errors.append(f"Unexpected enabled device: {dev_name}")

    # Ensure no empty or malformed version number.
    ver = cfg.get("CONFIG_VERSION_NUMBER", "").strip('"')
    if not re.fullmatch(r"[A-Za-z0-9._-]+", ver):
        errors.append(f"Invalid CONFIG_VERSION_NUMBER: {ver!r}")

    return errors


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", required=True, type=Path, help="Path to resolved .config")
    parser.add_argument(
        "--device",
        default="all",
        choices=("all",) + SUPPORTED_DEVICES,
        help="Target device(s) expected in .config",
    )
    args = parser.parse_args()

    errors = verify_config(args.config.read_text(encoding="utf-8"), args.device)
    if errors:
        print("Config verification FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    print(f"Config verification PASSED for device={args.device}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
