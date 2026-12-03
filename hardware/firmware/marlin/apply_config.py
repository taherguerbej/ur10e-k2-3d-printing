#!/usr/bin/env python3
"""Apply config/<name>.yaml overrides to a Marlin Configuration.h / Configuration_adv.h, verifying each one.

  python3 apply_config.py <Marlin/Marlin dir> config/sprite_pro_standalone.yaml [--report out.md]

Every override must match exactly one '#define NAME' line (active or commented) in its file, otherwise the
script stops: an upstream change can never silently skip one of our settings.
"""
import argparse
import re
import sys

import yaml


def apply(path_dir, cfg):
    files, report = {}, []
    for o in cfg['overrides']:
        fn = f"{path_dir}/{o['file']}"
        if fn not in files:
            files[fn] = open(fn).read().split('\n')
        lines = files[fn]
        name = o['define']
        rx = re.compile(r'^(\s*)(//\s*)?#define\s+' + re.escape(name) + r'(\s+(.*?))?(\s*//.*)?$')
        hits = [i for i, l in enumerate(lines) if rx.match(l)]
        if len(hits) != 1:
            sys.exit(f"[apply_config] {o['file']}: '{name}' found {len(hits)} times (need exactly 1)")
        i = hits[0]
        m = rx.match(lines[i])
        indent, commented, val, comment = m.group(1), bool(m.group(2)), (m.group(4) or '').strip(), m.group(5) or ''
        act = o['action']
        new = lines[i]
        if act == 'expect':
            want = str(o.get('value', '')).strip()
            if commented or val != want:
                sys.exit(f"[apply_config] {o['file']}: expected '#define {name} {want}', found: {lines[i].strip()}")
        elif act == 'set':
            new = f"{indent}#define {name} {o['value']}{comment}"
        elif act == 'enable':
            new = f"{indent}#define {name}{(' ' + val) if val else ''}{comment}"
        elif act == 'disable':
            new = f"{indent}//#define {name}{(' ' + val) if val else ''}{comment}"
        else:
            sys.exit(f'[apply_config] unknown action {act}')
        lines[i] = new
        report.append((o['file'], i + 1, name, act, lines[i].strip(), o.get('why', ''), o.get('status', '')))
    for fn, lines in files.items():
        with open(fn, 'w') as f:
            f.write('\n'.join(lines))
    return report


def load(path):
    """Load an override file; 'extends: other.yaml' (same folder) is applied first."""
    import os
    cfg = yaml.safe_load(open(path))
    base = cfg.get('extends')
    if base:
        parent = load(os.path.join(os.path.dirname(path), base))
        return {'overrides': parent['overrides'] + cfg.get('overrides', [])}
    return cfg


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('marlin_dir')
    ap.add_argument('config')
    ap.add_argument('--report')
    a = ap.parse_args()
    rep = apply(a.marlin_dir, load(a.config))
    print(f'[apply_config] {len(rep)} overrides applied and verified')
    if a.report:
        with open(a.report, 'w') as f:
            f.write('| file | line | define | action | resulting line | why | status |\n|---|---|---|---|---|---|---|\n')
            for r in rep:
                f.write('| ' + ' | '.join(str(x).replace('|', '\\|') for x in r) + ' |\n')


if __name__ == '__main__':
    main()
