# EWS377AP v3 front LED workaround

The [v3 device tree](https://github.com/ParkWardRR/openwrt-engenius-nss-edma/blob/72b39ab999/target/linux/qualcommax/dts/ipq8072-ews377ap-v3.dts) includes a [shared HK07 description](https://github.com/ParkWardRR/openwrt-engenius-nss-edma/blob/72b39ab999/target/linux/qualcommax/dts/ipq8072-engenius-ap-hk07.dtsi) with RGB status GPIOs 54–56. The OEM HK07 tree also has a separate `qca,ledc` node at `0x0191e000`. On one EWS377AP v3, the power light alone was lit with working Wi-Fi and Ethernet.

This optional userspace service reproduces normal running indications on the tested layout. It shifts eight bits, most significant first, using GPIO 18 for clock, GPIO 19 for data and GPIO 20 held high for clear. It samples carrier and packet counters every 100 ms and updates the shift register only when the mask changes. Early boot, recovery, scan and reset patterns are outside its scope.

| Light | Output bit | Trigger |
| --- | --- | --- |
| Power | 0x02 | Steady while running |
| LAN | 0x04 | Carrier and TX/RX on `lan` |
| 2.4 GHz | 0x08 | Carrier and TX on `phy1-*` |
| 5 GHz | 0x10 | Carrier and TX on `phy0-*` |

Physical observations on the v3 established the mapping. Mask `0x55` lit LAN and 5 GHz, `0x33` lit power and 5 GHz, and `0x0f` lit power, LAN and 2.4 GHz. With all links idle and up the resulting mask is `0x1e`.

## Opt-in installation

Use only on an EWS377AP v3 with the verified GPIO layout and PHY numbering. Do not combine with another LED workaround or native controller. Confirm the three lines are unclaimed, the LAN device is `lan` and the band mapping above matches `iw phy`. The service requires `ucode`, `ucode-mod-fs`, sysfs GPIO, debugfs pinctrl and procd. On a different layout or missing pinmux information, leave the service disabled.

Copy the two files to the AP's `/tmp` directory. Check for existing files and back up any previous customizations first. Run on the AP:

```sh
cp /tmp/ews377-leds.uc /etc/ews377-leds.uc
cp /tmp/ews377-leds.init /etc/init.d/ews377-leds
chmod 755 /etc/init.d/ews377-leds
/etc/init.d/ews377-leds start
```

Check the four indicators, including an idle interval and a file transfer. To keep it enabled across reboots, run `/etc/init.d/ews377-leds enable`. Recheck hardware ownership after any firmware upgrade before reinstalling.

To remove, run `/etc/init.d/ews377-leds disable`, then `/etc/init.d/ews377-leds stop`. Remove only the two installed files. The shift register may retain the last pattern until the next power cycle.

## Validation

The original service was tested on a v3 with `lan`, `phy1-ap0` and `phy0-sta0`. The additional pin ownership checks, GPIO cleanup and multiple virtual interface support in these files were tested offline. Run the tests from this directory using the OpenWrt build tree's host ucode:

```sh
python3 test.py /path/to/openwrt/staging_dir/hostpkg
```

The test substitutes temporary files for GPIO, board identity, pin ownership and network counters. It checks refusal on the wrong board or an occupied pin, line directions, output bit order, carrier changes, Wi-Fi TX and LAN RX activity, and cleanup. It does not need a connected AP.
