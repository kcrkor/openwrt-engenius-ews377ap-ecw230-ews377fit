"""Verify our local single-board sysupgrade, run from the OpenWrt tree."""
from pathlib import Path
import os, sys
if not __debug__:
    sys.exit('Run without Python optimization to enable all verification checks')
import hashlib, json, subprocess, tarfile, tempfile

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def run(*args):
    return subprocess.check_output(args, text=True).strip()

base = Path('bin/targets/qualcommax/ipq807x')
images = list(base.glob('*engenius_ews377ap-v3-squashfs-sysupgrade.bin'))
assert len(images) == 1, images
image = images[0]
print(image, image.stat().st_size, digest(image))
assert 8*1024**2 < image.stat().st_size < 95*1024**2
assert any(l.split()[0] == digest(image) and l.split()[-1].lstrip('*./') == image.name
           for l in (base/'sha256sums').read_text().splitlines() if l.strip())
manifest = next(base.glob('*engenius_ews377ap-v3.manifest')).read_text().splitlines()
packages = {line.split()[0] for line in manifest if line.strip()}
for pkg in ('ipq-wifi-engenius_ews377ap-v3','luci-ssl','luci-proto-wireguard','luci-proto-relay',
            'kmod-wireguard','wireguard-tools','kmod-tun','relayd','uhttpd','uhttpd-mod-ubus',
            'nss-tools','kmod-qca-nss-drv','kmod-qca-nss-ecm','kmod-qca-ppe-nss',
            'nss-firmware-ipq807x','kmod-ath11k-ahb','wpad-basic-mbedtls','dropbear'):
    assert pkg in packages, pkg
assert not any(p.startswith('netbird') for p in packages)
print('Package set verified, NetBird excluded')
with tempfile.TemporaryDirectory() as tmp:
    root = Path(tmp)
    meta = root/'meta'
    run('staging_dir/host/bin/fwtool','-i',meta,image)
    info = json.loads(meta.read_text())
    print(info['supported_devices'],info['version'])
    assert 'engenius,ews377ap-v3' in info['supported_devices']
    with tarfile.open(image) as arc:
        for item in ('kernel','root'):
            member, = [m for m in arc if m.name.endswith('/'+item) and m.isfile()]
            (root/item).write_bytes(arc.extractfile(member).read())
    assert run('fdtget',root/'kernel','/configurations','default')=='config@hk07'
    dt = run('fdtget',root/'kernel','/configurations/config@hk07','fdt')
    dtb = bytes.fromhex(''.join(i.zfill(2) for i in run('fdtget','-t','bx',root/'kernel','/images/'+dt,'data').split()))
    (root/'board.dtb').write_bytes(dtb)
    assert 'engenius,ews377ap-v3' in run('fdtget',root/'board.dtb','/','compatible')
    print('HK07 boot configuration and compatible string verified')
    rd=root/'fs'
    run('unsquashfs','-no-progress','-no-xattrs','-d',rd,root/'root','etc','lib','usr','www')
    assert digest(rd/'lib/firmware/ath11k/IPQ8074/hw2.0/board-2.bin')=='57c37327c85b0d6f53edb5eaf469723626dd78988b3736e49750ca1e7142d991'
    for path in ('www/cgi-bin/luci','www/luci-static/resources/protocol/wireguard.js',
                 'etc/rc.d/S80relayd',
                 'etc/uci-defaults/99-ews377-management','etc/init.d/nss','usr/bin/wg'):
        assert (rd/path).exists(), path
    here = Path(__file__).resolve().parent
    assert (rd/'etc/ews377-release').read_text().strip() == 'ews377ap-v3-luci-wg-rc1'
    assert digest(rd/'etc/uci-defaults/99-ews377-management') == digest(here/'99-ews377-management')
    assert os.readlink(rd/'etc/rc.d/S80relayd') == '../init.d/relayd'
    for name in ('uhttpd.key','uhttpd.crt','hotplug.d/iface/95-ews377-local'):
        assert not (rd/'etc'/name).exists(), name
    assert not list((rd/'etc/dropbear').glob('*_host_key'))
    assert (rd/'etc/shadow').read_text().splitlines()[0].split(':')[1] in ('','!','*','x')
    leds = here.parent/'ews377ap-v3-leds'
    enabled = os.environ.get('WITH_LEDS','0')
    assert enabled in ('0','1')
    if enabled == '1':
        init = rd/'etc/init.d/ews377-leds'
        assert init.stat().st_mode & 0o111 and digest(init) == digest(leds/'ews377-leds.init')
        assert digest(rd/'etc/ews377-leds.uc') == digest(leds/'ews377-leds.uc')
        for link in ('S98ews377-leds','K10ews377-leds'):
            assert os.readlink(rd/'etc/rc.d'/link) == '../init.d/ews377-leds'
    else:
        assert not (rd/'etc/ews377-leds.uc').exists(), 'Set WITH_LEDS=1 for the LED build'
        assert not (rd/'etc/init.d/ews377-leds').exists()
    for mod in ('wireguard','tun','ath11k_ahb','qca-nss-drv'):
        assert any((rd/'lib/modules').rglob(mod+'.ko*')), mod
    assert not (rd/'etc/dropbear/authorized_keys').exists()
    assert not (rd/'etc/config/wireless').exists()
    assert not (rd/'etc/config/network').exists()
    print('Board data, overlay, relay, LuCI protocol and kernel modules verified')
