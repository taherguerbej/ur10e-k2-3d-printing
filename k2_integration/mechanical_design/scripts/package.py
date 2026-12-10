#!/usr/bin/env python3
"""ZIP for the SolidWorks workstation: STEP files, macros, tables, parameters, instructions, figures and reports.
Only files of this project: no Creality photo or render, no team CAD (cad/original_components stays out)."""
import hashlib
import os
import sys
import zipfile

import k2cad as k

NAME = 'K2_UR10e_mechanical_design'
KEEP = [('README.md',), ('cad', 'generated_components'), ('cad', 'custom_brackets'), ('cad', 'assemblies'), ('solidworks',), ('parameters',), ('docs',), ('figures',),
        ('validation', 'validation_report.md'), ('validation', 'solidworks_macro_test.md'), ('validation', 'bracket_estimate.md'), ('validation', 'mass_properties.json'), ('validation', 'robot', 'summary.md'), ('validation', 'robot', 'trajectory', 'summary.md')]
SKIP = ('output', 'test', '__pycache__')


def main():
    out = os.path.join(k.ROOT, 'dist'); os.makedirs(out, exist_ok=True)
    files = []
    for parts in KEEP:
        p = os.path.join(k.ROOT, *parts)
        if os.path.isfile(p):
            files.append(p)
        for d, sub, names in os.walk(p):
            sub[:] = [s for s in sub if s not in SKIP]
            files += [os.path.join(d, n) for n in sorted(names)]
    bad = [f for f in files if 'original_components' in f or f.endswith(('.sldprt', '.swp'))]
    if bad:
        sys.exit(f'must not be packaged: {bad}')
    z = os.path.join(out, NAME + '.zip')
    man = []
    with zipfile.ZipFile(z, 'w', zipfile.ZIP_DEFLATED, compresslevel=9) as a:
        for f in files:
            r = os.path.relpath(f, k.ROOT)
            a.write(f, NAME + '/' + r)
            man.append(hashlib.sha256(open(f, 'rb').read()).hexdigest() + '  ' + r)
        a.writestr(NAME + '/MANIFEST.sha256', '\n'.join(man) + '\n')
    with zipfile.ZipFile(z) as a:
        assert a.testzip() is None
    print(f'{z}: {len(files)} files, {os.path.getsize(z)/1e6:.1f} MB')


if __name__ == '__main__':
    main()
