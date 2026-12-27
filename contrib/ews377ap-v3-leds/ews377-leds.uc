#!/usr/bin/ucode
'use strict';
import * as fs from 'fs';

if (trim(fs.readfile('/tmp/sysinfo/board_name') || '') != 'engenius,ews377ap-v3' ||
    fs.readfile('/var/run/ews377-leds.gpios') != '532\n531\n530\n')
	die('Start with /etc/init.d/ews377-leds');

const gpio = '/sys/class/gpio/';
const clk = fs.open(gpio + 'gpio530/value', 'w');
const dat = fs.open(gpio + 'gpio531/value', 'w');

function put(pin, bit) {
	if (pin.write(bit ? '1' : '0') != 1 || !pin.flush())
		die('LED output failed');
}

// MSB first. Clock on GPIO18, data on GPIO19, clear held high on GPIO20.
function display(mask) {
	for (let b = 7; b >= 0; b--) {
		put(clk, false);
		put(dat, mask & (1 << b));
		put(clk, true);
	}
	put(dat, false);
}

// LAN link/TX/RX, Wi-Fi link/TX. Follow netifd AP and STA names, including
// the radio changing mode or temporarily disappearing during a reload.
const ports = [ 'lan', 'phy1-*', 'phy0-*' ];
let prev = [], last = -1;
function sample() {
	let mask = 2;
	for (let i = 0; i < 3; i++) {
		let count = null;
		for (let dev in fs.glob('/sys/class/net/' + ports[i])) {
			if (int(fs.readfile(dev + '/carrier')) != 1)
				continue;
			count = (count ?? 0) + int(fs.readfile(dev + '/statistics/tx_packets'));
			if (i == 0)
				count += int(fs.readfile(dev + '/statistics/rx_packets'));
		}
		let bit = 4 << i;
		if (count != null && (prev[i] == null || prev[i] == count || !(last & bit)))
			mask |= bit;
		prev[i] = count;
	}
	if (mask != last) {
		display(mask);
		last = mask;
	}
}

while (true) {
	sample();
	sleep(100);
}
