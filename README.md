# ImmortalWrt Home Router Builds (`filogic` & `k2p`)

Pure package-only ImmortalWrt firmware builds tailored for a 3-zone DSA VLAN + whole-home roaming network (no baked-in `files/` overrides; all runtime configs are applied after flashing).

## Branches

| Branch | Devices | Upstream Base | Build Method | Release Tag |
| :--- | :--- | :--- | :--- | :--- |
| **`filogic`** (default) | CMCC RAX3000M (`cmcc_rax3000m`), Nokia EA0326GMP (`nokia_ea0326gmp`) | ImmortalWrt `master` pinned at `b84931d` (`2026-12-23`, includes `bridger 2026-11-22`, `firewall4 2026-12-23`, flow-offload roaming fixes `279704475`) + all 5 feeds pinned by commit | From-source single toolchain/kernel build with `CONFIG_TARGET_PER_DEVICE_ROOTFS=y` + kmods/packages archive | `filogic-b84931d-<device>` |
| **`k2p`** | Phicomm K2P (`phicomm_k2p`) | ImmortalWrt `v25.12.3` (stable 25.12, pure DSA, no `bridger`, includes `kmod-nft-bridge`) | Official SHA256-verified ImmortalWrt `25.12.3` ImageBuilder (~2 min) | `k2p-25.12.3` |

## `filogic` Package Selection

All images use pure `apk`, standard DSA (bridge hardware offloading enabled by default), `wpad-openssl`, and exclude `umdns`, `dawn`, `avahi-dbus-daemon`, and `wpad-basic-*`.

- **Shared base (RAX3000M + EA0326GMP)**:
  - `luci`, `luci-i18n-base-zh-cn`
  - `dnsmasq-full`
  - `wpad-openssl`
  - `bridger` (`2026-11-22` / `8c0806b7`), `tc-bpf`
  - `usteer`, `luci-app-usteer`, `luci-i18n-usteer-zh-cn`
  - `tailscale`, `luci-app-tailscale-community`, `luci-i18n-tailscale-community-zh-cn`
  - `luci-app-wol`, `luci-i18n-wol-zh-cn`, `etherwake`
- **RAX3000M only** (per-device rootfs; never installed on EA0326GMP):
  - `avahi-nodbus-daemon`
  - `mosdns`, `luci-app-mosdns`, `luci-i18n-mosdns-zh-cn`, `geo2txt`, `v2ray-geoip`, `v2ray-geosite` (pinned `sbwml/luci-app-mosdns` `v5`, replacing upstream `feeds/packages/net/mosdns`; default disabled)
  - `luci-app-openclash` (default disabled; place `mihomo` core under `/etc/openclash/core/` if needed)
  - `vlmcsd`, `luci-app-vlmcsd`, `luci-i18n-vlmcsd-zh-cn`
  - `miniupnpd-nftables`, `luci-app-upnp`, `luci-i18n-upnp-zh-cn`

## Triggering Builds

- Pushing changes to `filogic` builds both RAX3000M and EA0326GMP (`device=all`).
- Manual dispatch: **Actions → `immortalwrt-filogic` → Run workflow** (choose `all`, `cmcc_rax3000m`, or `nokia_ea0326gmp`), or:
  ```sh
  gh workflow run main.yml --repo NICOLE1224/immortalwrt-home --ref filogic -f device=all
  ```

## Release Assets

Each `filogic` release publishes:
- `*-squashfs-sysupgrade.itb` and `*-initramfs-recovery.itb` for each built device;
- Device bootloader artifacts (`*-preloader.bin`, `*-bl31-uboot.fip`);
- `immortalwrt-imagebuilder-*.tar.*` and `packages-kmods-filogic.tar.zst` (preserving exact ABI-matched kmods and `.apk` packages);
- `config.buildinfo`, `build-manifest.txt`, and `sha256sums.txt`.

## Post-Flash Notes

- Use `sysupgrade -n` (do not keep old settings) when switching from X-WRT or another major branch.
- Verify installed versions immediately after flashing:
  ```sh
  ubus call system board; uname -r
  apk list -I | grep -E '^(bridger|firewall4|wpad|mosdns|luci-app-mosdns|geo2txt|luci$)'
  ```
- `luci-app-mosdns` is installed with its default `enabled='0'`; configure DNS ports and forwarding in LuCI (or `/etc/config/mosdns`) before enabling it alongside `dnsmasq` / `openclash`.
