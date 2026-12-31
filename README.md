# ImmortalWrt Phicomm K2P (`k2p` branch)

Builds a clean, pure-DSA ImmortalWrt **`v25.12.3`** firmware image for **Phicomm K2P** (`phicomm_k2p`, `ramips/mt7621`, 16 MiB SPI-NOR) using the official SHA256-verified ImmortalWrt `25.12.3` ImageBuilder (~2 minutes on GitHub Actions).

See the default [`filogic`](../../tree/filogic) branch for CMCC RAX3000M and Nokia EA0326GMP.

## Package Policy

Pure package-only image (no baked-in `files/`):
- Included: `luci`, `luci-i18n-base-zh-cn`, `wpad-mbedtls` (replaces default `wpad-openssl` for flash headroom while preserving full `802.11r/k/v` + SAE), `usteer`, `luci-app-usteer`, `luci-i18n-usteer-zh-cn`, `luci-app-wol`, `luci-i18n-wol-zh-cn`, `etherwake`, `kmod-nft-bridge`.
- Verified excluded: `bridger`, `wpad-openssl`, `umdns`, `dawn`, `mosdns`, `luci-app-openclash`, `tailscale`.

## Triggering Builds

```sh
gh workflow run main.yml --repo NICOLE1224/immortalwrt-home --ref k2p
```

## Flashing Notes

- When migrating from X-WRT (swconfig) or another major release to ImmortalWrt 25.12 (DSA), always flash with `sysupgrade -n` (do not keep old settings).
- Leave the physical `wan` port (`gmac1`) unused when operating K2P as a VLAN-aware DSA AP; connect upstream Trunk to `lan1` and wired clients to `lan2`–`lan4` (`MT7530` hardware switch).
