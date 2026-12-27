"""Run with python3 test.py and host ucode (fs + uci) on PATH."""
from pathlib import Path
import json
import os
import subprocess
import tempfile

source = Path(__file__).with_name('cleanup.uc').read_text()
path = 'platform/soc@0/c000000.wifi'
good = f"""config wifi-device radio1
 option type mac80211
 option path {path}+1
 option band 2g
config wifi-device radio2
 option type mac80211
 option path {path}
 option band 5g
config wifi-iface uplink
 option device radio2
 option mode sta
 option ssid example
"""
candidate = """config wifi-device radio0
 option type mac80211
 option band 5g
 option channel 36
 option htmode HE80
config wifi-iface default_radio0
 option device radio0
 option network lan
 option mode ap
 option ssid OpenWrt
 option encryption none
 option disabled 1
"""
fixture = candidate + good

with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    board = root/'board.json'
    board.write_text(json.dumps({'wlan': {'phy0': {'path': path}, 'phy1': {'path': path+'+1'}}}))
    name = root/'board_name'
    name.write_text('engenius,ews377ap-v3\n')
    conf = root/'config'
    conf.mkdir()
    delta = root/'deltas'
    delta.mkdir()
    wireless = conf/'wireless'
    script = root/'fixture.uc'
    assert 'const ctx = cursor();' in source
    script.write_text(source.replace('/tmp/sysinfo/board_name', str(name))
                      .replace('/etc/board.json', str(board))
                      .replace('const ctx = cursor();', f"const ctx = cursor('{conf}', '{delta}');"))

    def check(text, apply=False, reject=False):
        wireless.write_text(text)
        cmd = [os.getenv('UCODE', 'ucode')]
        if os.getenv('UCODE_LIB'):
            cmd += ['-L', os.environ['UCODE_LIB']]
        cmd += [str(script)] + (['--apply'] if apply else [])
        result = subprocess.run(cmd, capture_output=True, text=True)
        assert (result.returncode != 0) == reject, result
        if reject or not apply:
            assert wireless.read_text() == text
        return wireless.read_text()

    check(fixture)
    for changed in (
        fixture.replace('disabled 1', 'disabled 0'),
        fixture.replace('option channel 36', 'option path /other'),
        fixture.replace('option channel 36', 'option channel 36\n option phy phy0'),
        fixture.replace('ssid OpenWrt', 'ssid Custom'),
        fixture.replace('option band 2g', 'option band 5g'),
        fixture.replace(path+'+1', 'unrelated'),
        fixture + 'config wifi-iface guest\n option device radio0\n',
        fixture + 'config wifi-device radio3\n',
        candidate,
    ):
        check(changed, apply=True, reject=True)
    name.write_text('engenius,ews377-fit\n')
    check(fixture, apply=True, reject=True)
    name.write_text('engenius,ews377ap-v3\n')
    pending = delta/'wireless'
    pending.write_text("wireless.radio1.channel='6'\n")
    check(fixture, apply=True, reject=True)
    pending.unlink()
    repaired = check(fixture, apply=True)
    assert 'radio0' not in repaired and 'uplink' in repaired and 'example' in repaired
    assert 'radio1' in repaired and 'radio2' in repaired and path+'+1' in repaired
    assert check(repaired, apply=True) == repaired
    print('PASS: dry run, 11 refusal cases, repair, idempotency')
