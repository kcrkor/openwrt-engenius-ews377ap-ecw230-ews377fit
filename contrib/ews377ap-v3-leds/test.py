"""Run with python3 test.py /path/to/staging_dir/hostpkg. No AP required."""
import pathlib
import subprocess
import sys
import tempfile

here = pathlib.Path(__file__).resolve().parent
host = pathlib.Path(sys.argv[1]).resolve()

with tempfile.TemporaryDirectory() as temp:
    root = pathlib.Path(temp)
    def write(path, content):
        file = root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(content)
        return file

    def isolate(script):
        for prefix in ('/sys/', '/tmp/sysinfo/', '/var/run/'):
            script = script.replace(prefix, temp + prefix)
        return script

    board = write('tmp/sysinfo/board_name', 'engenius,ews377ap-v3\n')
    gpio = 'sys/class/gpio/'
    write(gpio + 'gpiochip512/label', '1000000.pinctrl\n')
    write(gpio + 'gpiochip512/ngpio', '70\n')
    export = write(gpio + 'export', '')
    write(gpio + 'unexport', '')
    pinmux = write('sys/kernel/debug/pinctrl/1000000.pinctrl/pinmux-pins',
                   ''.join(f'pin {i} (GPIO_{i}): UNCLAIMED\n' for i in [18, 19, 20]))
    state = write('var/run/ews377-leds.gpios', '')
    state.unlink()
    init = isolate((here / 'ews377-leds.init').read_text())
    # Model GPIO sysfs creating the value/direction nodes on export.
    init = init.replace('echo "$n" >> "$state"', 'mkdir "$gpio/gpio$n"; echo "$n" >> "$state"')
    shell = write('init.sh', init)
    def claim(ok):
        rc = subprocess.run(['sh', '-c', '. "$1"; claim_lines', 'test', shell]).returncode
        assert (rc == 0) == ok
        if not ok:
            assert export.read_text() == ''

    board.write_text('engenius,ews377-fit\n')
    claim(False)
    board.write_text('engenius,ews377ap-v3\n')
    original = pinmux.read_text()
    pinmux.write_text(original.replace('GPIO_19): UNCLAIMED', 'GPIO_19): device'))
    claim(False)
    pinmux.write_text(original)
    claim(True)
    assert state.read_text() == '532\n531\n530\n'
    assert [(root / gpio / f'gpio{i}/direction').read_text().strip()
            for i in (532, 531, 530)] == ['high', 'low', 'high']
    # OpenWrt calls start_service again on reload. A marker alone must
    # never let the service reuse unowned lines or re-export its pins.
    export.write_text('')
    claim(False)
    pinmux.write_text(''.join(f'pin {i} (GPIO_{i}): GPIO 1000000.pinctrl:{i+512}\n'
                              for i in [18, 19, 20]))
    for i in (532, 531, 530):
        write(gpio + f'gpio{i}/direction', 'out\n')
    claim(True)
    assert export.read_text() == ''
    paths = ['lan', 'phy1-ap0', 'phy0-sta0', 'phy0-ap0']
    for port in paths:
        write('sys/class/net/' + port + '/carrier', '1\n')
        write('sys/class/net/' + port + '/statistics/tx_packets', '10\n')
        write('sys/class/net/' + port + '/statistics/rx_packets', '10\n')
    script = (here / 'ews377-leds.uc').read_text().split('while (true)')[0]
    script += """
function check(expected) {
	sample();
	if (last != expected) die(sprintf('wanted %d, got %d', expected, last));
}
check(30);
fs.writefile('/sys/class/net/lan/statistics/rx_packets', '11');
check(26);
check(30);
fs.writefile('/sys/class/net/phy1-ap0/statistics/rx_packets', '11');
check(30);
fs.writefile('/sys/class/net/phy1-ap0/statistics/tx_packets', '12');
check(22);
check(30);
fs.writefile('/sys/class/net/phy0-sta0/carrier', '0');
check(14);
check(30);
fs.writefile('/sys/class/net/phy0-ap0/carrier', '0');
check(14);
fs.writefile('/sys/class/net/phy1-ap0/carrier', '0');
fs.writefile('/sys/class/net/lan/carrier', '0');
check(2);
"""
    test = write('test.uc', isolate(script))
    subprocess.run([host / 'bin/ucode', '-L', host / 'lib/ucode/*.so', test], check=True)
    data = (root / gpio / 'gpio531/value').read_text()
    assert data == ''.join(f'{mask:08b}0' for mask in [30, 26, 30, 22, 30, 14, 30, 14, 2])
    subprocess.run(['sh', '-c', '. "$1"; service_stopped', 'test', shell], check=True)
    assert not state.exists()
    print('PASS: board and pin guards, directions, masks, TX/RX, link changes, cleanup')
