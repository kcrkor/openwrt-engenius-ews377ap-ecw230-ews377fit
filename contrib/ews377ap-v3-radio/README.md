# EWS377AP v3 duplicate radio check

On one EWS377AP v3 running the v0.5.1 image, `wifi status` reported
`retry_setup_failed: true` for a pathless `radio0`. The two actual radios
were mapped correctly by `radio1` (2.4 GHz) and `radio2` (5 GHz).
Removing the disabled orphan and its default interface on that unit
allowed both remaining sections to initialize successfully. The station,
access point and Ethernet relay worked after a subsequent sysupgrade.

The generator in `/lib/wifi/mac80211.uc` skips a PHY with no path.
Its `radio_exists()` function cannot match an existing device section
that lacks all three identifiers (path, PHY and MAC address). A subsequent
discovery can therefore allocate another section for the same band.
What originally caused the first section to lose its identifier is unknown.

## Optional repair

Run this manually from a wired SSH session. Keep a private backup of
`/etc/config/wireless` and finish or discard pending edits first.
Copy `cleanup.uc` to the AP and run:

```sh
ucode cleanup.uc
```

By default the command only checks the observed layout. It refuses to
act on an unexpected board, pending wireless edits, a customized pair,
extra radio devices, additional references or mismatched radio paths.
Do not install this as a startup script. A valid 5 GHz radio can also be
named `radio0`.

If the dry run identifies the disabled pair, apply and reload:

```sh
ucode cleanup.uc --apply && wifi reload
wifi status
```

Reloading briefly interrupts Wi-Fi. Check that the remaining devices
retain their original paths and interface assignments. The helper does
not renumber radios or change network settings.

## Tests

Run `python3 test.py` on a host with `ucode`, `fs` and `uci`. The tests use
temporary wireless configurations and a fixture board description. They
exercise the default dry run, refusal cases, a successful repair and a
second run on an already repaired configuration. The manual cleanup was
tested on hardware. The helper itself was tested with isolated fixtures.
