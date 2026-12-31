#!/usr/bin/env python3
"""Unit tests for filogic configure, verify-config, and export-artifacts scripts."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent
sys.path.insert(0, str(SCRIPT_DIR))

import configure  # noqa: E402


# Bridge module names that contain hyphens.
def _load_hyphen_module(filename: str):
    import importlib.util

    spec = importlib.util.spec_from_file_location(filename.replace("-", "_"), SCRIPT_DIR / filename)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


verify_mod = _load_hyphen_module("verify-config.py")
export_mod = _load_hyphen_module("export-artifacts.py")


class FilogicScriptsTest(unittest.TestCase):
    def test_all_devices_config_passes_verification(self) -> None:
        text = configure.render_config("all", "master-b84931d")
        errors = verify_mod.verify_config(text, "all")
        self.assertEqual(errors, [])
        self.assertIn("CONFIG_IMAGEOPT=y", text)
        self.assertIn("CONFIG_LUCI_LANG_zh_Hans=y", text)
        self.assertIn("CONFIG_PACKAGE_bridger=y", text)
        self.assertIn("CONFIG_PACKAGE_tc-bpf=y", text)
        self.assertIn("CONFIG_PACKAGE_luci=y", text)
        self.assertIn("CONFIG_PACKAGE_avahi-nodbus-daemon=m", text)
        self.assertIn("CONFIG_PACKAGE_mosdns=m", text)
        self.assertIn("CONFIG_PACKAGE_geo2txt=m", text)
        self.assertIn("CONFIG_PACKAGE_v2ray-geoip=m", text)
        self.assertIn("CONFIG_PACKAGE_v2ray-geosite=m", text)
        self.assertIn("CONFIG_PACKAGE_luci-app-mosdns=m", text)
        self.assertIn("CONFIG_PACKAGE_luci-i18n-mosdns-zh-cn=m", text)
        self.assertIn("CONFIG_PACKAGE_luci-app-openclash=m", text)
        self.assertIn("CONFIG_PACKAGE_miniupnpd-nftables=m", text)
        self.assertIn("CONFIG_PACKAGE_luci-app-upnp=m", text)
        self.assertIn("CONFIG_PACKAGE_luci-i18n-upnp-zh-cn=m", text)
        self.assertIn('# CONFIG_PACKAGE_umdns is not set', text)
        self.assertIn('# CONFIG_PACKAGE_dawn is not set', text)
        self.assertIn('# CONFIG_PACKAGE_avahi-dbus-daemon is not set', text)
        self.assertIn('# CONFIG_PACKAGE_miniupnpd-iptables is not set', text)
        self.assertIn(
            'CONFIG_TARGET_DEVICE_PACKAGES_mediatek_filogic_DEVICE_nokia_ea0326gmp=""',
            text,
        )

    def test_single_ea0326gmp_excludes_rax_only_packages(self) -> None:
        text = configure.render_config("nokia_ea0326gmp", "master-b84931d")
        errors = verify_mod.verify_config(text, "nokia_ea0326gmp")
        self.assertEqual(errors, [])
        self.assertIn("# CONFIG_PACKAGE_mosdns is not set", text)
        self.assertIn("# CONFIG_PACKAGE_geo2txt is not set", text)
        self.assertIn("# CONFIG_PACKAGE_v2ray-geoip is not set", text)
        self.assertIn("# CONFIG_PACKAGE_v2ray-geosite is not set", text)
        self.assertIn("# CONFIG_PACKAGE_luci-app-mosdns is not set", text)
        self.assertIn("# CONFIG_PACKAGE_luci-i18n-mosdns-zh-cn is not set", text)
        self.assertIn("# CONFIG_PACKAGE_luci-app-openclash is not set", text)
        self.assertIn("# CONFIG_PACKAGE_avahi-nodbus-daemon is not set", text)
        self.assertIn("# CONFIG_PACKAGE_miniupnpd-nftables is not set", text)
        self.assertIn("# CONFIG_PACKAGE_luci-app-upnp is not set", text)
        self.assertIn("# CONFIG_PACKAGE_luci-i18n-upnp-zh-cn is not set", text)

    def test_verifier_catches_rax_package_leaking_into_base_when_ea_built(self) -> None:
        text = configure.render_config("all", "master-b84931d")
        broken = text.replace("CONFIG_PACKAGE_mosdns=m", "CONFIG_PACKAGE_mosdns=y")
        errors = verify_mod.verify_config(broken, "all")
        self.assertTrue(any("CONFIG_PACKAGE_mosdns" in e for e in errors))

    def test_verifier_catches_excluded_package(self) -> None:
        text = configure.render_config("all", "master-b84931d")
        broken = text.replace("# CONFIG_PACKAGE_umdns is not set", "CONFIG_PACKAGE_umdns=y")
        errors = verify_mod.verify_config(broken, "all")
        self.assertTrue(any("CONFIG_PACKAGE_umdns" in e for e in errors))

    def test_prepare_feeds_generates_pinned_feeds_conf(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            src = Path(tmp) / "src"
            subprocess.run(
                ["sh", str(SCRIPT_DIR / "prepare-feeds.sh"), str(src)],
                check=True,
            )
            feeds_text = (src / "feeds.conf").read_text(encoding="utf-8")
            self.assertIn("immortalwrt/packages.git^2ae29a3b91592a597af54299b48e99dd47d888fd", feeds_text)
            self.assertIn("immortalwrt/luci.git^d350e7c51abb1a82488bc9c90ba65e4c5604e8b9", feeds_text)
            self.assertIn("openwrt/routing.git^519acc39b13a55272937b13dee6c837c9dba1a8d", feeds_text)

    def test_prepare_custom_packages_replaces_feed_mosdns(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            fake_repo = root / "fake-mosdns"
            for subdir in ("mosdns", "luci-app-mosdns", "geo2txt"):
                (fake_repo / subdir).mkdir(parents=True)
                (fake_repo / subdir / "Makefile").write_text(f"PKG_NAME:={subdir}\n", encoding="utf-8")

            subprocess.run(["git", "init", str(fake_repo)], check=True, stdout=subprocess.DEVNULL)
            subprocess.run(["git", "-C", str(fake_repo), "config", "user.email", "test@example.com"], check=True)
            subprocess.run(["git", "-C", str(fake_repo), "config", "user.name", "Test"], check=True)
            subprocess.run(["git", "-C", str(fake_repo), "add", "."], check=True)
            subprocess.run(
                ["git", "-C", str(fake_repo), "commit", "-m", "init"],
                check=True,
                stdout=subprocess.DEVNULL,
            )
            rev = subprocess.check_output(["git", "-C", str(fake_repo), "rev-parse", "HEAD"], text=True).strip()

            src = root / "immortalwrt"
            feed_mosdns = src / "feeds" / "packages" / "net" / "mosdns"
            feed_mosdns.mkdir(parents=True)
            (feed_mosdns / "Makefile").write_text("PKG_NAME:=mosdns\n", encoding="utf-8")
            link_dir = src / "package" / "feeds" / "packages"
            link_dir.mkdir(parents=True)
            (link_dir / "mosdns").symlink_to("../../../feeds/packages/net/mosdns")

            env = {
                "PATH": "/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin",
                "MOSDNS_REPO": str(fake_repo),
                "MOSDNS_COMMIT": rev,
            }
            subprocess.run(
                ["sh", str(SCRIPT_DIR / "prepare-custom-packages.sh"), str(src)],
                check=True,
                env=env,
                stdout=subprocess.DEVNULL,
            )

            self.assertFalse((link_dir / "mosdns").exists())
            self.assertFalse((link_dir / "mosdns").is_symlink())
            self.assertFalse(feed_mosdns.exists())
            self.assertTrue((src / "package" / "custom" / "mosdns" / "mosdns" / "Makefile").is_file())
            self.assertTrue((src / "package" / "custom" / "mosdns" / "luci-app-mosdns" / "Makefile").is_file())
            self.assertTrue((src / "package" / "custom" / "mosdns" / "geo2txt" / "Makefile").is_file())

    def test_export_artifacts_writes_manifest_and_checksums(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            src = root / "immortalwrt"
            target = src / "bin" / "targets" / "mediatek" / "filogic"
            (target / "packages").mkdir(parents=True)
            (src / "bin" / "packages" / "aarch64_cortex-a53").mkdir(parents=True)

            rax_img = "immortalwrt-mediatek-filogic-cmcc_rax3000m-squashfs-sysupgrade.itb"
            ea_img = "immortalwrt-mediatek-filogic-nokia_ea0326gmp-squashfs-sysupgrade.itb"
            (target / rax_img).write_bytes(b"rax-image")
            (target / ea_img).write_bytes(b"ea-image")
            (target / "immortalwrt-mediatek-filogic-nokia_ea0326gmp-preloader.bin").write_bytes(b"bl2")
            (target / "packages" / "kmod-dummy.apk").write_bytes(b"kmod")
            (src / "bin" / "packages" / "aarch64_cortex-a53" / "mosdns.apk").write_bytes(b"apk")
            (src / ".config").write_text(configure.render_config("all", "master-b84931d"), encoding="utf-8")

            profiles = {
                "version_number": "master-b84931d",
                "version_code": "r42600-b84931d",
                "linux_kernel": {"version": "6.18.68"},
                "profiles": {
                    "cmcc_rax3000m": {"images": [{"name": rax_img, "type": "sysupgrade"}]},
                    "nokia_ea0326gmp": {"images": [{"name": ea_img, "type": "sysupgrade"}]},
                },
            }
            (target / "profiles.json").write_text(json.dumps(profiles), encoding="utf-8")

            out = root / "out"
            export_mod.export_artifacts(src, out, "all", REPO_ROOT / "sources.env")

            self.assertTrue((out / rax_img).is_file())
            self.assertTrue((out / ea_img).is_file())
            self.assertTrue((out / "packages-kmods-filogic.tar.zst").is_file())
            self.assertTrue((out / "sha256sums.txt").is_file())
            self.assertTrue((out / "build-manifest.txt").is_file())
            subprocess.run(["sha256sum", "-c", "sha256sums.txt"], cwd=out, check=True)


if __name__ == "__main__":
    unittest.main()
