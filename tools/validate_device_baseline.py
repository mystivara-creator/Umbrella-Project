#!/usr/bin/env python3
"""Validate captured device facts. Does not validate a kernel build or flash safety."""
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
PATHS = (
    ROOT / 'config/devices/kunzite-global.json',
    ROOT / 'config/devices/kunzite-china.json',
)

def validate_file(path: pathlib.Path) -> None:
    d = json.loads(path.read_text(encoding='utf-8'))
    required = ('model', 'codename', 'board', 'mod_device', 'hyperos',
                'kernel_release', 'architecture', 'kmi_family', 'kmi_generation',
                'page_size_bytes', 'source_status', 'flash_status')
    for key in required:
        if key not in d:
            raise ValueError(f'{path.name}: missing field: {key}')
    match = re.fullmatch(r'(\d+\.\d+\.\d+)-android(\d+)-(\d+)-g[0-9a-f]+-ab\d+-(\d+)k', d['kernel_release'])
    if not match:
        raise ValueError(f'{path.name}: unexpected kernel release format')
    version, android, generation, pages_k = match.groups()
    if d['kmi_family'] != f'android{android}-{version.rsplit(".", 1)[0]}':
        raise ValueError(f'{path.name}: KMI family mismatch')
    if int(generation) != d['kmi_generation']:
        raise ValueError(f'{path.name}: KMI generation mismatch')
    if int(pages_k) * 1024 != d['page_size_bytes']:
        raise ValueError(f'{path.name}: page size mismatch')
    if d['source_status'] not in ('unverified', 'verified'):
        raise ValueError(f'{path.name}: invalid source_status: {d["source_status"]}')
    if d['flash_status'] not in ('not_approved', 'fastboot_boot_verified', 'approved'):
        raise ValueError(f'{path.name}: invalid flash_status: {d["flash_status"]}')
    if d['source_status'] == 'unverified' and d['flash_status'] != 'not_approved':
        raise ValueError(f'{path.name}: unverified source cannot claim flash readiness')

def main():
    for path in PATHS:
        validate_file(path)
    print(f'Umbrella device baselines ({len(PATHS)}): PASS')

if __name__ == '__main__':
    try:
        main()
    except (ValueError, OSError, json.JSONDecodeError) as exc:
        print(f'FAIL: {exc}', file=sys.stderr)
        sys.exit(1)
