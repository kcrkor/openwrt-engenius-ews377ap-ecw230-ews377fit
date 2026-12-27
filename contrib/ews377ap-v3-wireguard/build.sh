#!/usr/bin/env bash
# Build inside a new directory. No installation or flash step.
set -euo pipefail
export LC_ALL=C
here=$(cd -- "$(dirname -- "$0")" && pwd)
revision=72b39ab999937b7710ae8e621101c2ee5769f58d
target=${1:?Usage: bash build.sh /path/to/new-tree}
jobs=${JOBS:-8}
[[ "$jobs" =~ ^[1-9][0-9]*$ ]] || exit 2
[[ "$target" != *[[:space:]]* ]] || { echo "Use a path without spaces" >&2; exit 2; }
mkdir -- "$target"
cd -- "$target"
git init -q
git remote add origin https://github.com/ParkWardRR/openwrt-engenius-nss-edma.git
git fetch --depth 1 origin "$revision"
git checkout --detach FETCH_HEAD
test "$(git rev-parse HEAD)" = "$revision"
cp "$here/feeds.conf" feeds.conf
mkdir -p feeds
while read -r type name spec; do
    [[ "$type" = src-git && "$spec" =~ ^https://github.com/.+\^[0-9a-f]{40}$ ]]
    feed="feeds/$name"
    git init -q "$feed"
    git -C "$feed" remote add origin "${spec%^*}"
    git -C "$feed" fetch --depth 1 origin "${spec##*^}"
    git -C "$feed" checkout --detach FETCH_HEAD
    test "$(git -C "$feed" rev-parse HEAD)" = "${spec##*^}"
done < feeds.conf
./scripts/feeds update -i
./scripts/feeds install -a
cp "$here/config.buildinfo" .config
make defconfig
grep -qx 'CONFIG_TARGET_PROFILE="DEVICE_engenius_ews377ap-v3"' .config
for pkg in luci-ssl luci-proto-wireguard wireguard-tools kmod-wireguard kmod-tun relayd nss-tools ipq-wifi-engenius_ews377ap-v3; do
    grep -Fxq "CONFIG_PACKAGE_$pkg=y" .config || { echo "Missing $pkg" >&2; exit 1; }
done
install -Dm755 "$here/99-ews377-management" files/etc/uci-defaults/99-ews377-management
mkdir -p files/etc/rc.d
ln -s ../init.d/relayd files/etc/rc.d/S80relayd
export WITH_LEDS=${WITH_LEDS:-0}
[[ "$WITH_LEDS" == 0 || "$WITH_LEDS" == 1 ]] || exit 2
echo ews377ap-v3-luci-wg-rc1 > files/etc/ews377-release
if [[ $WITH_LEDS == 1 ]]; then
    leds="$here/../ews377ap-v3-leds"
    install -Dm755 "$leds/ews377-leds.init" files/etc/init.d/ews377-leds
    install -Dm644 "$leds/ews377-leds.uc" files/etc/ews377-leds.uc
    ln -s ../init.d/ews377-leds files/etc/rc.d/S98ews377-leds
    ln -s ../init.d/ews377-leds files/etc/rc.d/K10ews377-leds
fi
make -j"$jobs" download
make -j"$jobs"
python3 "$here/verify.py"
