#!/usr/bin/ucode
'use strict';
import { readfile } from 'fs';
import { cursor } from 'uci';

// This is an opt-in repair for one observed v3 layout. Never run on hotplug.
if (length(ARGV) > 1 || (length(ARGV) && ARGV[0] != '--apply'))
	die('Usage: ucode cleanup.uc [--apply]\n');
if (trim(readfile('/tmp/sysinfo/board_name')) != 'engenius,ews377ap-v3')
	die('Expected an EWS377AP v3.\n');

const board = json(readfile('/etc/board.json'));
const path = 'platform/soc@0/c000000.wifi';
if (board.wlan?.phy0?.path != path || board.wlan?.phy1?.path != path + '+1')
	die('Expected the two AP-HK07 radio paths.\n');

const ctx = cursor();
const config = ctx.get_all('wireless');
const changes = ctx.changes('wireless');
if (!config || !changes || length(changes.wireless))
	die('Missing wireless configuration or pending wireless changes.\n');
if (!config.radio0 && !config.default_radio0) {
	print('No orphan present.\n');
	exit(0);
}

function exact(section, expected) {
	if (!section || section['.anonymous'])
		return false;
	for (let k, v in expected)
		if (section[k] !== v)
			return false;
	for (let k in section)
		if (substr(k, 0, 1) != '.' && !(k in expected))
			return false;
	return true;
}

if (!exact(config.radio0, {
	'.type': 'wifi-device', type: 'mac80211', band: '5g', channel: '36', htmode: 'HE80'
}) || !exact(config.default_radio0, {
	'.type': 'wifi-iface', device: 'radio0', network: 'lan', mode: 'ap',
	ssid: 'OpenWrt', encryption: 'none', disabled: '1'
}))
	die('The candidate differs from the disabled pathless stock pair.\n');

for (let name, s in config) {
	if (name != 'default_radio0' && s.device == 'radio0')
		die('Another section uses radio0.\n');
	if (s['.type'] == 'wifi-device' && index(['radio0', 'radio1', 'radio2'], name) < 0)
		die('Unexpected additional device.\n');
}
for (let name, band in { radio1: '2g', radio2: '5g' }) {
	let s = config[name];
	if (s?.['.type'] != 'wifi-device' || s.type != 'mac80211' || s.band != band ||
	    s.path != (band == '2g' ? path + '+1' : path))
		die('Expected radio1 and radio2 to match both physical radios.\n');
}

if (!length(ARGV)) {
	print('Would remove wireless.default_radio0 and wireless.radio0 only.\n');
	exit(0);
}
if (!ctx.delete('wireless', 'default_radio0') ||
    !ctx.delete('wireless', 'radio0') || !ctx.commit('wireless'))
	die('Wireless UCI update failed.\n');
print('Removed the disabled pathless pair. Radio numbering is unchanged.\n');
