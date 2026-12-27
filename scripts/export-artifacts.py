#!/usr/bin/env python3
"""Export built filogic images, bootloaders, ImageBuilder, kmods/packages, manifest, and sha256sums."""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import subprocess
from pathlib import Path

from configure import SUPPORTED_DEVICES, resolve_devices


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_sources_env(path: Path) -> dict[str, str]:
    result: dict[str, str] = {}
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, val = line.split("=", 1)
        result[key.strip()] = val.strip().strip('"').strip("'")
    return result


def export_artifacts(
    source_dir: Path,
    output_dir: Path,
    device_arg: str,
    sources_env: Path,
) -> list[Path]:
    selected = resolve_devices(device_arg)
    target_dir = source_dir / "bin" / "targets" / "mediatek" / "filogic"
    profiles_path = target_dir / "profiles.json"
    if not profiles_path.is_file():
        raise FileNotFoundError(f"Missing profiles.json: {profiles_path}")

    profiles_data = json.loads(profiles_path.read_text(encoding="utf-8"))
    profiles = profiles_data.get("profiles", {})

    if output_dir.exists():
        shutil.rmtree(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    exported: list[Path] = []

    def copy_file(src: Path, dest_name: str | None = None) -> Path:
        dst = output_dir / (dest_name or src.name)
        shutil.copy2(src, dst)
        exported.append(dst)
        return dst

    manifest_lines: list[str] = [
        "# ImmortalWrt filogic build manifest",
        f"device_selection={device_arg}",
        f"selected_devices={','.join(selected)}",
        f"version_number={profiles_data.get('version_number', '')}",
        f"version_code={profiles_data.get('version_code', '')}",
        f"linux_kernel={profiles_data.get('linux_kernel', {}).get('version', '')}",
        "",
        "[pinned_sources]",
    ]
    for key, val in parse_sources_env(sources_env).items():
        manifest_lines.append(f"{key}={val}")

    manifest_lines.append("")
    manifest_lines.append("[images]")

    for dev in selected:
        if dev not in profiles:
            raise KeyError(f"Device {dev} not found in {profiles_path}")
        info = profiles[dev]
        images = info.get("images", [])
        if not images:
            raise ValueError(f"No images exported for device {dev}")
        for img in images:
            src = target_dir / img["name"]
            if not src.is_file():
                raise FileNotFoundError(f"Missing built image: {src}")
            dst = copy_file(src)
            manifest_lines.append(f"{dev}:{img.get('type', 'image')}={dst.name}")

        # Export bootloader artifacts matching this device prefix (preloader / bl31-uboot.fip).
        for artifact in sorted(target_dir.glob(f"*{dev}-*")):
            if artifact.is_file() and (
                artifact.name.endswith("-preloader.bin")
                or artifact.name.endswith("-bl31-uboot.fip")
            ):
                if artifact.name not in {p.name for p in exported}:
                    dst = copy_file(artifact)
                    manifest_lines.append(f"{dev}:bootloader={dst.name}")

        # Export per-device package manifest if generated.
        for mf in sorted(target_dir.glob(f"*{dev}*.manifest")):
            if mf.is_file():
                dst = copy_file(mf)
                manifest_lines.append(f"{dev}:manifest={dst.name}")

    # Export ImageBuilder archive.
    ib_candidates = sorted(target_dir.glob("immortalwrt-imagebuilder-*"))
    for ib in ib_candidates:
        if ib.is_file():
            dst = copy_file(ib)
            manifest_lines.append(f"imagebuilder={dst.name}")

    # Export built kmods and .apk packages so ABI-matched packages are preserved forever.
    pkg_inputs: list[str] = []
    if (target_dir / "packages").is_dir():
        pkg_inputs.append("bin/targets/mediatek/filogic/packages")
    if (source_dir / "bin" / "packages" / "aarch64_cortex-a53").is_dir():
        pkg_inputs.append("bin/packages/aarch64_cortex-a53")
    if pkg_inputs:
        archive_path = output_dir / "packages-kmods-filogic.tar.zst"
        subprocess.run(
            ["tar", "--zstd", "-cf", str(archive_path), "-C", str(source_dir), *pkg_inputs],
            check=True,
        )
        exported.append(archive_path)
        manifest_lines.append(f"packages_archive={archive_path.name}")

    # Export resolved .config and global manifest if present.
    dot_config = source_dir / ".config"
    if dot_config.is_file():
        dst = copy_file(dot_config, "config.buildinfo")
        manifest_lines.append(f"config_sha256={sha256_file(dst)}")

    for global_mf in sorted(target_dir.glob("*.manifest")):
        if global_mf.is_file() and global_mf.name not in {p.name for p in exported}:
            dst = copy_file(global_mf)
            manifest_lines.append(f"target_manifest={dst.name}")

    manifest_path = output_dir / "build-manifest.txt"
    manifest_path.write_text("\n".join(manifest_lines) + "\n", encoding="utf-8")
    exported.append(manifest_path)

    # Generate sha256sums.txt covering every exported file except sha256sums.txt itself.
    checksum_lines = [
        f"{sha256_file(path)}  {path.name}"
        for path in sorted(exported, key=lambda p: p.name)
    ]
    sums_path = output_dir / "sha256sums.txt"
    sums_path.write_text("\n".join(checksum_lines) + "\n", encoding="utf-8")
    exported.append(sums_path)

    print(f"Exported {len(exported)} files to {output_dir}")
    return exported


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--device", default="all", choices=("all",) + SUPPORTED_DEVICES)
    parser.add_argument("--sources-env", required=True, type=Path)
    args = parser.parse_args()

    export_artifacts(args.source, args.output, args.device, args.sources_env)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
