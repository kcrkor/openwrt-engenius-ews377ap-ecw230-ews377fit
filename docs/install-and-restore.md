# Install OpenWrt on the EnGenius EWS377AP v3 — the friendly guide

This guide covers serial installation, installation over stock SSH and the
experimental web updater. Choose the [image for your model](hardware-variants.md)
before you start.

New to flashing? Don't worry — every step says exactly what to type and what you
should see. A short [glossary](#glossary-plain-english) at the end explains the jargon
(UART, u-boot, "slot", "brick"). If a word is unfamiliar, it's defined there.

---

## 0. Is this for you? (30-second read)

- **Hardware:** EnGenius **EWS377AP v3**, **ECW230v3**, or **EWS377-FIT**.
  Each model needs its own Wi-Fi board file. Exclude the EWS377AP v1 and v2.
- **Access:** The EWS377AP v3 v0.5.1 image includes SSH and `apk`. LuCI availability
  depends on the build.
- **The risk, honestly:** flashing firmware can **brick** (permanently kill) a device.
  This build is community-made and unofficial. We've designed the steps to be
  recoverable, but *you* are responsible for your hardware.
- **Golden rule:** **make your own backup first** (Section 2). Your access point's
  Wi-Fi calibration and MAC address are unique to it — no one else's backup can
  replace them.

> **Check the model and the installed firmware.** The stock web updater checks
> the Senao `product_id` against the running firmware. The UART and SSH paths
> bypass that check. Use the correct model's image and verify physical offsets
> and active partitions [on your own unit](#3b-ssh-path--from-stock-no-serial).

---

## 1. Pick your path

<!-- METHOD-B-STATUS: mechanism-proven-persistence-unit-blocked -->
> 🧪 **Easy path (web upload): the HTTP mechanism now works — persistence needs a
> second unit to confirm.** The earlier "rejected" result was a `product_id` header
> mismatch, not a request-contract problem — the OEM's `upload.cgi` checks the image
> against the *running* firmware's own SKU identity. Re-headed correctly, upload →
> stage → flash-trigger all genuinely work over HTTP, no UART needed for that part. But
> on the one test unit available, the resulting boot hangs on a reproducible bad NAND
> block in the spare slot — a hardware issue on that unit, not the image or mechanism
> (confirmed: two different image types failed at the identical block). Full findings:
> [`reference/method-b-findings.md`](../reference/method-b-findings.md). Use the
> reliable or SSH path for now; **if you try the easy path and it works cleanly on your
> unit, please report it** — see the tracking issue linked from the README.

| | 🟢 Reliable path (recommended) | 🔵 SSH path (no serial) | 🟡 Easy path |
|---|---|---|---|
| **How** | Serial cable + bootloader commands | `ubiformat` over stock SSH | Upload one file in the vendor web page |
| **Tools needed** | A USB-to-serial (UART) adapter, ~$10, and opening the case | An SSH client and reachable stock firmware | Compatible web image and serial recovery access |
| **Difficulty** | Moderate (copy-paste commands) | Moderate (copy-paste commands) | Easy |
| **Proven?** | ✅ Yes, on real hardware | Reported on one EWS377AP v3 running stock v3.9.3 | 🧪 HTTP mechanism proven, persistence unconfirmed (see status box) |
| **If it goes wrong** | You're already on serial — recover in place | You'll *need* a serial cable to recover | You'll *need* a serial cable to recover |
| **Go to** | [Section 4](#4-reliable-path--serial-cable) | [Section 3b](#3b-ssh-path--from-stock-no-serial) | [Section 3](#3-easy-path--web-upload) |

Serial gives you a recovery console during the install. Keep a serial adapter
available even if you choose the [SSH path](#3b-ssh-path--from-stock-no-serial),
which follows the [WAX218 approach](wax218-equivalence.md).

---

## 2. Back up your device FIRST (everyone, no exceptions)

For the serial path, back up as described below. On the tested EWS377AP v3
layout you can also [save the firmware partitions over stock SSH](#back-up-and-stage-the-image).
Keep a copy of the official stock firmware for your model as well.

> ⚠️ **Newer units (EWS377-FIT with u-boot 2.1.0, 512 MiB RAM): do NOT read a whole
> 111 MiB slot in one `nand read`.** On these units u-boot's own control device tree
> lives at `0x4a970ec0`, inside `0x44000000 + 0x6f00000`; the read overwrites it and the
> AP resets. Read in chunks of at most `0x2000000` (32 MiB) to `0x44000000` and join the
> parts on the TFTP server. Also: those units keep the MAC in the u-boot env and the
> `cert` partition, **not** in ART — and `0x0–0x1000000` contains the unit's cloud
> private key, so never publish that backup. See
> [`docs/ews377-fit-hardware-validation.md`](ews377-fit-hardware-validation.md).

**Full backup over serial (recommended):** connect UART (Section 4.1), interrupt the
bootloader, then:
```
setenv ipaddr <your-ap-ip> ; setenv serverip <your-pc-ip> ; ping $serverip
nand read 0x44000000 0x1000000 0x6f00000 ; tftpput 0x44000000 0x6f00000 backup-rootfs.bin
nand read 0x44000000 0x8800000 0x6f00000 ; tftpput 0x44000000 0x6f00000 backup-rootfs_1.bin
nand read 0x44000000 0x7f00000 0x900000  ; tftpput 0x44000000 0x900000  backup-wififw.bin
printenv
```
(`tftpput` sends the file to a TFTP server on your PC — see Section 4.2.) Copy the
`printenv` output into a text file too. **Keep these off the device.** They're how you
get stock back byte-for-byte (Section 6).

> You do **not** need to (and must not) back up or write the ART / bootloader area
> below `0x1000000`. Leaving it untouched is what keeps recovery possible.

---

## 3. Easy path — web upload

**No web-upload image ships with v0.5.1.** Use the [SSH](#3b-ssh-path--from-stock-no-serial)
or [serial](#4-reliable-path--serial-cable) path for that release. Keep the
factory UBI, initramfs and sysupgrade images out of the stock web uploader.

The experimental web method needs an image specifically packaged for the OEM
updater and the running firmware's SKU. A successful upload can write the
standby NAND slot and change the next boot. **Do not assume that a power cycle
restores stock.** The test in [the web findings](../reference/method-b-findings.md)
reached the OpenWrt kernel but hung during boot. Another tester reported
[rejections even with matching stock firmware](https://github.com/ParkWardRR/openwrt-engenius-ews377ap-ecw230-ews377fit/issues/3).

If testing a release with a matching web image, follow its release-specific
instructions and have a serial recovery path. Report the exact image, stock
firmware, first boot and subsequent reboot in [issue #1](https://github.com/ParkWardRR/openwrt-engenius-ews377ap-ecw230-ews377fit/issues/1).
The SSH result below is independent of the web updater.

---

## 3b. SSH path — from stock, no serial

One EWS377AP v3 running standalone EnGenius **`v3.9.3_c1.9.51`** installed
[release v0.5.1](https://github.com/ParkWardRR/openwrt-engenius-ews377ap-ecw230-ews377fit/releases/tag/v0.5.1)
over SSH without opening the case. It booted from NAND, mounted a writable overlay,
and returned after a second software reboot with the same SSH host key. This test
used the factory UBI directly and bypassed the OEM web updater. Other stock
versions and models may behave differently. Have serial recovery available.

### Check the stock login and partition layout

On this unit, SSH was disabled initially. Enabling **Management → Advanced → SSH
Setting** exposed Dropbear on **port 22**. The stock `admin` login returned
`uid=0(root)` and port 8822 refused connections. Other builds have exposed
`root` on port 8822. Use the account and port provided by your firmware.
Managed devices may disable SSH.

Use a trusted wired connection. In a POSIX shell on your PC, set `AP` to the
stock management address and run the read-only checks below. If the stock
server only offers an RSA/SHA-1 host key, add `-o HostKeyAlgorithms=+ssh-rsa`
to this device's SSH invocation only.

```sh
AP=192.168.1.1  # replace with the stock management address
stock_ssh() { ssh -p 22 "admin@$AP" "$@"; }
stock_ssh '
  id
  command -v ubiformat
  command -v fw_setenv
  fw_printenv active_fw
  cat /proc/mtd
  for f in /sys/class/mtd/mtd*/offset /sys/class/ubi/ubi[0-9]*/mtd_num; do
    [ -r "$f" ] && echo "$f $(cat "$f")"
  done
  df -h /tmp
'
```

On the tested unit `active_fw=1`, `ubi0` used MTD 14 and `ubi1` used MTD 15.
The kernel reports offsets in decimal. Only the **first** of these four
partitions was rewritten.

| Stock partition | Stock label | Offset in bytes | Hex | Size |
|---|---|---:|---|---:|
| mtd12 | rootfs_1 | 16777216 | 0x01000000 | 111 MiB |
| mtd13 | 0:WIFIFW_1 | 133169152 | 0x07f00000 | 9 MiB |
| mtd14 | rootfs | 142606336 | 0x08800000 | 111 MiB |
| mtd15 | 0:WIFIFW | 258998272 | 0x0f700000 | 9 MiB |

**Stop if the layout or active slot differs**, if MTD 12 is attached, or if you
cannot verify root access and the required tools. Changing `active_fw` only
selects a future boot. It does not move the running system off a partition.
Use the [serial path](#4-reliable-path--serial-cable) if unsure.

### Back up and stage the image

Before writing, save both firmware slots, both Wi-Fi partitions and the boot
environment privately on your PC. The following example assumes the exact
layout above and a binary-safe POSIX shell. Check each file's size and compare
its checksum with an independent read. These are logical MTD reads without
NAND spare bytes. Keep the environment file private.

```sh
(
  set -e
  umask 077
  mkdir stock-backup
  stock_ssh 'fw_printenv' > stock-backup/environment.txt
  for i in 12 13 14 15; do
    stock_ssh "cat /dev/mtd$i" > "stock-backup/mtd$i.bin"
  done
  wc -c stock-backup/*.bin
  sha256sum stock-backup/*.bin > stock-backup/SHA256SUMS
  for i in 12 13 14 15; do
    stock_ssh "cat /dev/mtd$i" | cmp "stock-backup/mtd$i.bin" -
  done
)
```

Verify the [factory image checksum](#43-download--verify-the-image) and make sure
there is enough room in `/tmp`. For EWS377AP v3 **v0.5.1**, transfer the file to
RAM and compare a readback with the original. Continue only if they match.

```sh
IMAGE=openwrt-qualcommax-ipq807x-engenius_ews377ap-v3-squashfs-factory.ubi
SHA256=fe201013e4b7113a123de6cbb38e914afd114b53854d6a608088a6db82ebde22
printf '%s  %s\n' "$SHA256" "$IMAGE" | sha256sum -c - &&
  stock_ssh 'umask 077; cat > /tmp/openwrt.ubi' < "$IMAGE" &&
  stock_ssh 'cat /tmp/openwrt.ubi' | cmp "$IMAGE" -
```

### Write the inactive slot and verify the result

The write below **erases slot 0**. Leave slot 1 selected until you have checked
the write. Never format the bootloader, ART or any partition below `0x01000000`.

```sh
stock_ssh '
  set -e
  test "$(fw_printenv active_fw)" = active_fw=1
  test "$(cat /sys/class/ubi/ubi0/mtd_num)" = 14
  test "$(cat /sys/class/ubi/ubi1/mtd_num)" = 15
  test "$(cat /sys/class/mtd/mtd12/offset)" = 16777216
  test "$(cat /sys/class/mtd/mtd12/size)" = 116391936
  test "$(wc -c < /tmp/openwrt.ubi)" -eq 15204352
  for f in /sys/class/ubi/ubi[0-9]*/mtd_num; do
    test "$(cat "$f")" != 12
  done
  ubiformat /dev/mtd12 -f /tmp/openwrt.ubi -y
'
```

Check the exit status and output before proceeding. On the tested unit all 116
image erase blocks matched on readback after accounting for UBI erase-counter
headers. There were no bad blocks or ECC failures. A raw whole-partition hash
will differ from the image because of those headers and the remaining space.

Only after a successful write, select slot 0, verify the selection and reboot.

```sh
stock_ssh '
  fw_setenv active_fw 0 &&
    test "$(fw_printenv active_fw)" = active_fw=0 &&
    sync && reboot
'
```

Continue to [First boot](#5-first-boot).

---

## 4. Reliable path — serial cable

This is the proven method. You'll connect a serial adapter, interrupt the bootloader,
and write OpenWrt over the network with three commands.

### 4.1 Connect the serial console
- Get a **3.3V USB-to-TTL serial adapter** (FT232/CP2102/CH340 — a few dollars).
  **3.3V, not 5V** — 5V can damage the board.
- Open the AP and find header **J2**. Connect **GND↔GND, the AP's TX↔adapter RX,
  AP's RX↔adapter TX**. Do **not** connect the voltage pin.
- On your PC open a serial terminal at **115200 baud, 8N1** (e.g. `screen /dev/ttyUSB0 115200`,
  or PuTTY on Windows). Power on the AP — you should see boot text.

### 4.2 Set up a TFTP server on your PC
The AP pulls the firmware from your PC over **TFTP**. Install one (`sudo apt install
tftpd-hpa` on Linux, `brew install tftp-hpa` on macOS, or Tftpd64 on Windows) and put
the downloaded images in its serving folder. Note your PC's IP.

### 4.3 Download + verify the image
Grab **`…-squashfs-factory.ubi`** and **`SHA256SUMS`** from the
[release](https://github.com/ParkWardRR/openwrt-engenius-ews377ap-ecw230-ews377fit/releases):
```
sha256sum -c SHA256SUMS --ignore-missing   # must print: ...factory.ubi: OK
```

### 4.4 (Optional but nice) test-drive in RAM first
This boots OpenWrt entirely in memory — **nothing is written**, so it's totally safe.
Power on, press a key to stop the countdown and get the `=>` bootloader prompt, then:

> **EWS377-FIT / u-boot 2.1.0:** there is no countdown. After `U-Boot 2016.01 …
> V2.1.0` the console shows a menu (`2` TFTP-flash system, `4` boot command line,
> `9` TFTP-flash bootloader, `e` erase env). Press **`4`** to reach the `IPQ807x#`
> prompt (never `9` or `e`). The stock console password prompt is not needed.

```
setenv serverip <your-pc-ip> ; setenv ipaddr <an-unused-ip-on-your-lan>
tftpboot 0x44000000 openwrt-…-initramfs-uImage.itb
bootm 0x44000000
```
If it boots to `root@OpenWrt:/#`, everything's compatible. Power-cycle to return to
stock, then do the real install below.

### 4.5 Install OpenWrt (writes to flash)
At the `=>` prompt:
```
setenv serverip <your-pc-ip> ; setenv ipaddr <an-unused-ip-on-your-lan> ; ping $serverip
tftpboot 0x44000000 openwrt-…-squashfs-factory.ubi
```
Check the line it prints — **`Bytes transferred = ... (e80000 hex)`**. If it's not
`e80000`, stop and re-download.
```
nand device 0
nand erase 0x1000000 0x6f00000
nand write 0x44000000 0x1000000 0xe80000
setenv active_fw 0 ; saveenv
reset
```
That's it. The AP reboots into OpenWrt. (Seeing `Skipping bad block` during the write
is normal — the chip has one factory-marked bad spot and the tool handles it.)

Continue to [First boot](#5-first-boot).

---

## 5. First boot

- **Find the lease.** On the tested EWS377AP v3 v0.5.1 image, `network.lan.proto`
  is `dhcp`. The EWS377-FIT also uses a DHCP client. Connect the AP to an isolated
  network with a DHCP server and find its Ethernet MAC in the lease list. A direct
  cable between two DHCP clients provides no lease. On the tested unit only the
  power LED lit, but the AP sent DHCP Discover packets with hostname `OpenWrt`.
- **Secure the AP before connecting it to a shared network.** Use `ssh root@<lease-ip>`
  and run `passwd` immediately. The tested first boot accepted SSH without a
  password. Verify the new host key when switching from stock firmware.
- **Check the running system.** The tested image reported `OpenWrt SNAPSHOT r0-8637312`,
  kernel `6.18.44`, `ubi0` on MTD 12 and a writable `/overlay`. It used `apk` and
  shipped without LuCI or uHTTPd. Use SSH if no web interface is installed.
- **Configure Wi-Fi** with UCI or LuCI if available. Set an SSID and WPA2 or
  WPA3 before enabling each network.

**Upgrading later:** verify the checksum of your model's `…-squashfs-sysupgrade.bin`,
back up your settings and test the file with `sysupgrade -T /tmp/image.bin` after
copying it to that path. If validation passes, use `sysupgrade /tmp/image.bin`
for a compatible upgrade with settings retained. The `-n` flag discards settings.
Use the factory UBI only for the initial install.

---

## 6. Go back to stock EnGenius firmware

**Slot 0 restore on the verified 1 GiB layout only.** Use this unit's own
full slot 0 backup from Section 2. Stop if the RAM buffer is unsafe, the
partition map differs or any operation fails. Do not use this sequence on
512 MiB units.
```
setenv serverip <your-pc-ip> ; setenv ipaddr <an-unused-ip> ; ping $serverip
tftpboot 0x44000000 backup-rootfs.bin
```
Before erasing, verify the TFTP transfer completed with exactly 0x6f00000
bytes and compare a checksum of the RAM buffer with the saved backup.
Stop on any mismatch or if you cannot verify the transfer.
```
nand device 0
nand erase 0x1000000 0x6f00000
nand write 0x44000000 0x1000000 0x6f00000
setenv active_fw 0 ; saveenv
reset
```
(To get the size in hex: `printf '0x%x\n' $(stat -c%s backup-rootfs.bin)`.) If you also
backed up `backup-wififw.bin`, write it to `0x7f00000` the same way. Restore any
`ethaddr`/serial env values from your saved `printenv`.

**Or, from an official file:** once stock boots again, just reinstall any official
EnGenius EWS377AP v3 firmware through the normal EnGenius updater.

---

## 7. Troubleshooting & recovery

| Symptom | What it means / fix |
|---|---|
| Web upload rejected ("INVALID VALUE OF ARGUMENTS") | Check the package and SKU. A matching `product_id` alone does not guarantee acceptance. See [Section 3](#3-easy-path--web-upload). |
| Web upload accepted but reboots to stock | Easy path didn't take → use the [serial path](#4-reliable-path--serial-cable). |
| Cannot verify the slot 0 offset, active slot or required tools | Stop and use the [serial path](#4-reliable-path--serial-cable). |
| Stock SSH refused on port 8822 | Check the SSH setting and firmware. On standalone EWS377AP v3 v3.9.3, the enabled service accepted `admin` on port 22. |
| Only power LED lit, no response at the stock address | Check for a DHCP lease and try SSH. See [First boot](#5-first-boot). |
| No serial output at all | Wrong baud (use 115200 8N1), TX/RX swapped, or wrong header. Try swapping TX/RX. |
| `Bytes transferred` ≠ `e80000` | Bad/incomplete download — re-verify `SHA256SUMS`, re-fetch. |
| Boots but no `root@OpenWrt` / kernel panic on mount | You likely wrote the wrong slot — OpenWrt must go to slot 0 (`0x1000000`). Re-do Section 4.5. |
| Totally dead, only the `=>` prompt | Fine — TFTP the image back per Section 4.5, or restore stock (Section 6). |
| Wi-Fi radios missing | Reboot once; first boot initializes calibration. |

**You are only truly bricked if the ART/bootloader area is damaged — and these steps
never touch it.** As long as you get a `=>` prompt over serial, you can always
reinstall.

---

## Glossary (plain English)

- **UART / serial console** — a text console on the board over a 3-wire cable; how you
  talk to the bootloader. Needs a **3.3V USB-to-serial adapter**.
- **u-boot / bootloader** — the tiny program that runs first and loads the OS. The
  `=>` prompt is its command line. `bootipq` is its "boot the firmware" command.
- **TFTP** — a dead-simple file server; the bootloader uses it to pull the image from
  your PC.
- **slot** — this AP has two firmware "slots" (A/B). OpenWrt must live in **slot 0**
  (`0x1000000`). The vendor updater can write to the standby slot.
- **UBI / `factory.ubi`** — the flash filesystem format OpenWrt is packaged in.
- **ART** — a small factory partition holding your Wi-Fi calibration and MAC address.
  **Unique per device; never erase it** — that's the one real way to brick.
- **brick** — a device that won't boot and can't be recovered. Following this guide
  (backups + never touching ART) keeps that from happening.

## Appendix — partition map & why it works

| Region | Offset | Size | Note |
|---|---|---|---|
| bootloader / config / **ART** | `0x0`–`0x1000000` | 16 MiB | **never touch** |
| slot 0 | `0x1000000` | 111 MiB | ← OpenWrt goes here |
| wififw | `0x7f00000` | 9 MiB | leave as-is |
| slot 1 | `0x8800000` | 111 MiB | vendor A/B slot (unused by OpenWrt) |
| wififw_1 | `0xf700000` | 9 MiB | leave as-is |

> **Label warning:** The tested EWS377AP v3 running stock v3.9.3 labeled
> physical slot 0 `rootfs_1` and the running slot 1 `rootfs`. On OpenWrt the
> same slot 0 appeared as `rootfs`. Check [physical offsets and UBI attachments](#3b-ssh-path--from-stock-no-serial).
> `/proc/mtd` shows names and sizes but omits offsets.

Two device-specific details make OpenWrt boot on the stock bootloader: the FIT kernel
image must expose a config named **`config@hk07`** (the bootloader picks the config by
board name), and OpenWrt must be installed to **slot 0** (`0x1000000`). Both are baked
into these images — you don't have to do anything. Full write-up:
`PORT-STATUS-ews377ap-v3.md` on the
[`openwrt-nss-edma`](https://github.com/ParkWardRR/openwrt-engenius-nss-edma) `ews377ap-v3` branch.
