#!/usr/bin/env python3
"""Extract the zlib-compressed Klipper data dictionary embedded in an MCU firmware image.

Hardware-free: reads a .bin file only. Usage:
    python3 -I extract_klipper_dict.py <firmware.bin> [--out dict.json]
Prints version, build_versions, config constants and the command/response list.
"""
import argparse, json, sys, zlib, hashlib

def find_dicts(data):
    out = []
    for i in range(len(data) - 2):
        if data[i] != 0x78 or data[i + 1] not in (0x01, 0x5e, 0x9c, 0xda):
            continue
        try:
            d = zlib.decompressobj()
            raw = d.decompress(data[i:i + 200000])
        except zlib.error:
            continue
        if raw.startswith(b'{') and b'"commands"' in raw:
            try:
                out.append((i, json.loads(raw)))
            except ValueError:
                pass
    return out

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('bin')
    ap.add_argument('--out')
    a = ap.parse_args()
    data = open(a.bin, 'rb').read()
    print('file', a.bin, 'size', len(data), 'sha256', hashlib.sha256(data).hexdigest())
    # Cortex-M vector table: initial SP, reset handler
    sp = int.from_bytes(data[0:4], 'little'); rv = int.from_bytes(data[4:8], 'little')
    print('vector: SP=0x%08x reset=0x%08x' % (sp, rv))
    found = find_dicts(data)
    if not found:
        print('no Klipper data dictionary found'); return 1
    off, dct = found[0]
    print('dictionary at offset 0x%x' % off)
    for k in ('version', 'build_versions', 'app', 'license'):
        if k in dct:
            print(k, ':', dct[k])
    print('config:', json.dumps(dct.get('config', {}), sort_keys=True))
    print('enumerations keys:', sorted(dct.get('enumerations', {}).keys()))
    print('n_commands', len(dct.get('commands', {})), 'n_responses', len(dct.get('responses', {})))
    for c in sorted(dct.get('commands', {})):
        print('  CMD ', c)
    for r in sorted(dct.get('responses', {})):
        print('  RESP', r)
    if a.out:
        json.dump(dct, open(a.out, 'w'), indent=1, sort_keys=True)
    return 0

if __name__ == '__main__':
    sys.exit(main())
