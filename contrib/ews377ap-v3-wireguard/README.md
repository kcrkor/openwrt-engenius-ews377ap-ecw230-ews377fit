# EWS377AP v3 with LuCI HTTPS and WireGuard

This opt-in profile builds the 1 GiB EWS377AP v3 by itself. It pins the [v0.5.1 build tree](https://github.com/ParkWardRR/openwrt-engenius-nss-edma/commit/72b39ab999937b7710ae8e621101c2ee5769f58d) and four feeds. It keeps the matching ath11k board file, kernel 6.18.44 and NSS stack. It includes `luci-ssl`, `luci-proto-wireguard`, `wireguard-tools`, `kmod-wireguard`, `kmod-tun`, `luci-proto-relay` and `relayd`. NetBird is omitted.

This is a historical snapshot for reproducing a hardware test. Review subsequent security fixes before deploying it. Do not mix kernel modules from a different kernel ABI, even if the kernel version string matches.

## Build and inspect

Use a non-root account on a Linux filesystem with [OpenWrt build prerequisites](https://openwrt.org/docs/guide-developer/toolchain/install-buildsystem), Git, Python 3, `fdtget` and `unsquashfs`. On Ubuntu the last two are in `device-tree-compiler` and `squashfs-tools`. Start in this directory and choose a new destination without spaces.

```sh
JOBS=8 bash build.sh "$HOME/ews377-wg"
```

The script verifies the pinned checkout and feed revisions, runs `make defconfig`, checks the selected profile, then downloads and compiles. It does not flash a device. For the [optional LED service](../ews377ap-v3-leds/README.md), review its GPIO requirements first and set `WITH_LEDS=1` on the build command. The service defaults to off in this recipe. RC1 was built with `WITH_LEDS=1`. Its guarded service started automatically on the tested board.

The build runs `verify.py` from the generated build tree. It checks SHA-256, model metadata, HK07 FIT selection, compatible string, packages, kernel modules and the Wi-Fi board file against the tested device. To repeat that check, run `python3 /path/to/this/directory/verify.py` from the tree root, also setting `WITH_LEDS=1` for an LED build. The resulting `*-engenius_ews377ap-v3-squashfs-sysupgrade.bin` is under `bin/targets/qualcommax/ipq807x/`. Use it only on an already supported OpenWrt installation of this model. Never upload it through the EnGenius stock updater. Back up the current configuration, have serial recovery available, and run `sysupgrade -T` on the device before upgrading. Stop on any validation failure.

## Management and networking

Set a strong root password over a trusted connection **before** a settings-preserving upgrade. The included first-boot script enables the HTTPS redirect. If no root password hash is present, it restricts HTTPS to loopback. Keep SSH access available. In that case, after setting a password, configure the desired HTTPS listener in `/etc/config/uhttpd` over SSH and restart uHTTPd. Use a trusted management network. No user passwords, SSH identities, WireGuard peers or Wi-Fi credentials are supplied.

For a repeater, the tested setup used a 5 GHz station with a DHCP lease and a 2.4 GHz AP bridged to Ethernet. Four-address authentication failed with the test router. IPv4 forwarding worked with `relayd`. When the upstream address of the AP worked from the router side but replies to downstream clients took the wrong path, setting the relay interface's `ipaddr` to the current station lease enabled `relayd -L` and restored LuCI access. Keep it synchronized with DHCP changes. The build leaves that topology-specific setup to the operator.

## Results on one physical unit

The RC1 marker in `/rom/etc/ews377-release` reads `ews377ap-v3-luci-wg-rc1`. The [tested manifest](tested.manifest) records the package versions in the flashed image. Its sysupgrade file measured 14,960,916 bytes and had SHA-256 `ea620395aca1adaa77e81277fe5664129e0ef98f6db9edda4f6e577d8dd75611`. This is a reference for that artifact only. Local signing keys, metadata and overlay choices can change a rebuild's hash.

- Upgrade from v0.5.1 to the first LuCI build, then to RC1, retained the SSH host key, access settings and two radio configurations. OpenWrt reported `r0-72b39ab` on slot 0, with 75 MiB free on the overlay.
- Authenticated LuCI access, the status page and the WireGuard protocol JavaScript succeeded over HTTPS.
- The kernel loaded WireGuard and TUN. Creating a temporary WireGuard interface, querying it with `wg` and deleting it succeeded. No VPN peer handshake or throughput test was performed.
- Both radios came up. An Ethernet-bound HTTPS request through the 5 GHz uplink returned HTTP 200. The earlier v0.5.1 repeater test also recorded a client joining the 2.4 GHz AP.
- On the earlier build, a signed upstream package index resolved a dry-run NetBird installation without additional modules at test time. Future feed compatibility can change.
