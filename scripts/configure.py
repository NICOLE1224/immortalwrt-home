#!/usr/bin/env python3
"""Generate a deterministic ImmortalWrt .config for mediatek/filogic devices."""
from __future__ import annotations

import argparse
from pathlib import Path

TARGET = "mediatek"
SUBTARGET = "filogic"
BOARD = f"{TARGET}_{SUBTARGET}"

SUPPORTED_DEVICES = ("cmcc_rax3000m", "nokia_ea0326gmp")

# Built into the shared base rootfs for both RAX3000M and EA0326GMP.
SHARED_BASE_PACKAGES = (
    "luci",
    "luci-i18n-base-zh-cn",
    "dnsmasq-full",
    "wpad-openssl",
    "bridger",
    "tc-bpf",
    "usteer",
    "luci-app-usteer",
    "luci-i18n-usteer-zh-cn",
    "tailscale",
    "luci-app-tailscale-community",
    "luci-i18n-tailscale-community-zh-cn",
    "luci-app-wol",
    "luci-i18n-wol-zh-cn",
    "etherwake",
)

# Per-device extra packages (compiled as =m and installed only into that device's rootfs).
DEVICE_EXTRA_PACKAGES: dict[str, tuple[str, ...]] = {
    "cmcc_rax3000m": (
        "avahi-nodbus-daemon",
        "mosdns",
        "geo2txt",
        "v2ray-geoip",
        "v2ray-geosite",
        "luci-app-mosdns",
        "luci-i18n-mosdns-zh-cn",
        "luci-app-openclash",
        "vlmcsd",
        "luci-app-vlmcsd",
        "luci-i18n-vlmcsd-zh-cn",
        "miniupnpd-nftables",
        "luci-app-upnp",
        "luci-i18n-upnp-zh-cn",
    ),
    "nokia_ea0326gmp": (),
}

# Packages explicitly excluded to avoid provider/port conflicts or unwanted daemons.
EXCLUDED_PACKAGES = (
    "dnsmasq",
    "wpad-basic-mbedtls",
    "wpad-basic-openssl",
    "wpad-mbedtls",
    "avahi-dbus-daemon",
    "umdns",
    "dawn",
    "luci-app-dawn",
    "luci-i18n-dawn-zh-cn",
    "miniupnpd-iptables",
)


def resolve_devices(device_arg: str) -> list[str]:
    if device_arg == "all":
        return list(SUPPORTED_DEVICES)
    if device_arg in SUPPORTED_DEVICES:
        return [device_arg]
    raise ValueError(f"Unsupported device: {device_arg}")


def render_config(device_arg: str, version_number: str) -> str:
    selected = resolve_devices(device_arg)
    lines: list[str] = [
        f"CONFIG_TARGET_{TARGET}=y",
        f"CONFIG_TARGET_{BOARD}=y",
        "CONFIG_TARGET_MULTI_PROFILE=y",
        "CONFIG_TARGET_PER_DEVICE_ROOTFS=y",
        "# CONFIG_TARGET_ALL_PROFILES is not set",
    ]

    for dev in SUPPORTED_DEVICES:
        dev_key = f"CONFIG_TARGET_DEVICE_{BOARD}_DEVICE_{dev}"
        pkg_key = f"CONFIG_TARGET_DEVICE_PACKAGES_{BOARD}_DEVICE_{dev}"
        if dev in selected:
            lines.append(f"{dev_key}=y")
            extras = " ".join(DEVICE_EXTRA_PACKAGES[dev])
            lines.append(f'{pkg_key}="{extras}"')
        else:
            lines.append(f"# {dev_key} is not set")

    lines.extend(
        [
            "CONFIG_DEVEL=y",
            "CONFIG_BUILD_LOG=y",
            "CONFIG_IMAGEOPT=y",
            "CONFIG_LUCI_LANG_zh_Hans=y",
            # Keep IB disabled: CONFIG_IB=y forces kernel builds for every filogic
            # profile and trips on unrelated upstream ltc_vl7m19k with PER_DEVICE_ROOTFS.
            "# CONFIG_IB is not set",
            "# CONFIG_SDK is not set",
            "# CONFIG_ALL_KMODS is not set",
            "# CONFIG_ALL_NONSHARED is not set",
            "CONFIG_JSON_OVERVIEW_IMAGE_INFO=y",
            "CONFIG_VERSIONOPT=y",
            f'CONFIG_VERSION_NUMBER="{version_number}"',
        ]
    )

    for pkg in SHARED_BASE_PACKAGES:
        lines.append(f"CONFIG_PACKAGE_{pkg}=y")

    # Select per-device extras as modular (=m) so they are packaged as .apk and
    # installed exclusively into their owning device's rootfs.
    modular_extras: list[str] = []
    for dev in selected:
        for pkg in DEVICE_EXTRA_PACKAGES[dev]:
            if pkg not in modular_extras:
                modular_extras.append(pkg)
    for pkg in modular_extras:
        lines.append(f"CONFIG_PACKAGE_{pkg}=m")

    # Explicitly disable extras belonging only to unselected devices.
    for dev in SUPPORTED_DEVICES:
        if dev not in selected:
            for pkg in DEVICE_EXTRA_PACKAGES[dev]:
                if pkg not in modular_extras:
                    lines.append(f"# CONFIG_PACKAGE_{pkg} is not set")

    for pkg in EXCLUDED_PACKAGES:
        lines.append(f"# CONFIG_PACKAGE_{pkg} is not set")

    return "\n".join(lines) + "\n"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path, help="ImmortalWrt source directory")
    parser.add_argument(
        "--device",
        default="all",
        choices=("all",) + SUPPORTED_DEVICES,
        help="Target device(s) to include",
    )
    parser.add_argument(
        "--version-number",
        required=True,
        help="Version string written to CONFIG_VERSION_NUMBER",
    )
    args = parser.parse_args()

    config_path = args.source / ".config"
    config_path.parent.mkdir(parents=True, exist_ok=True)
    config_path.write_text(render_config(args.device, args.version_number), encoding="utf-8")
    print(f"Wrote {config_path} for device={args.device}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
