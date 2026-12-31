#!/usr/bin/env python3
"""Unit tests for k2p branch configuration and manifest verification."""
from __future__ import annotations

import importlib.util
import re
import unittest
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
REPO_ROOT = SCRIPT_DIR.parent


def _load(filename: str):
    spec = importlib.util.spec_from_file_location(filename.replace("-", "_"), SCRIPT_DIR / filename)
    assert spec and spec.loader
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


verifier = _load("verify-k2p-manifest.py")


class K2PScriptsTest(unittest.TestCase):
    def test_sources_env_has_valid_pinned_sha256(self) -> None:
        text = (REPO_ROOT / "sources.env").read_text(encoding="utf-8")
        vals = {}
        for line in text.splitlines():
            line = line.strip()
            if not line or line.startswith("#") or "=" not in line:
                continue
            k, v = line.split("=", 1)
            vals[k.strip()] = v.strip().strip('"')
        self.assertEqual(vals["IMMORTALWRT_RELEASE"], "25.12.3")
        self.assertEqual(vals["PROFILE"], "phicomm_k2p")
        self.assertRegex(vals["IMAGEBUILDER_SHA256"], r"^[0-9a-f]{64}$")
        self.assertTrue(vals["IMAGEBUILDER_URL"].startswith("https://downloads.immortalwrt.org/releases/25.12.3/"))

    def test_packages_txt_policy(self) -> None:
        pkgs = [
            line.strip()
            for line in (SCRIPT_DIR / "packages.txt").read_text(encoding="utf-8").splitlines()
            if line.strip() and not line.strip().startswith("#")
        ]
        for req in ("luci", "-wpad-openssl", "wpad-mbedtls", "usteer", "luci-app-wol", "etherwake", "kmod-nft-bridge"):
            self.assertIn(req, pkgs)
        for bad in ("bridger", "mosdns", "luci-app-openclash", "tailscale", "umdns", "dawn"):
            self.assertNotIn(bad, pkgs)

    def test_manifest_verifier_accepts_good_and_rejects_bad(self) -> None:
        good = "\n".join(
            [
                "base-files - 1660",
                "etherwake - 1.09",
                "kmod-nft-bridge - 6.12.122-r1",
                "luci - 25.12",
                "luci-app-usteer - 1",
                "luci-app-wol - 1",
                "luci-i18n-base-zh-cn - 1",
                "usteer - 1",
                "wpad-mbedtls - 1",
            ]
        )
        self.assertEqual(verifier.verify_manifest(good), [])

        with_bridger = good + "\nbridger - 2025.10.23\n"
        errors = verifier.verify_manifest(with_bridger)
        self.assertTrue(any("bridger" in e for e in errors))

        missing_luci = "\n".join(l for l in good.splitlines() if not l.startswith("luci "))
        errors2 = verifier.verify_manifest(missing_luci)
        self.assertTrue(any("luci" in e for e in errors2))


if __name__ == "__main__":
    unittest.main()
