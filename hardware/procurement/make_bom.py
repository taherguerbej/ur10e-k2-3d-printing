#!/usr/bin/env python3
"""bom.csv -> bom.md with essential / optional subtotals (min-max, EUR, estimates). Standard library only."""
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
rows = list(csv.DictReader(open(os.path.join(HERE, 'bom.csv'))))
out = ['# Bill of materials: Sprite Pro + SKR Mini E3 V3.0 on the UR10e (preliminary)', '',
       '> Generated from `bom.csv` by `make_bom.py`. **Prices are estimates** (EUR, rounded, from 2026 retail '
       'listings where `price_basis` says so; otherwise engineering estimates). Not a purchase order: '
       'check stock, region, VAT and shipping. Items marked BLOCKED wait for verified geometry.', '']
for prio in ('essential', 'optional'):
    sel = [r for r in rows if r['priority'] == prio]
    lo = sum(float(r['qty']) * float(r['unit_eur_min']) for r in sel)
    hi = sum(float(r['qty']) * float(r['unit_eur_max']) for r in sel)
    out += [f'## {prio.capitalize()} ({len(sel)} lines, ≈ {lo:.0f}–{hi:.0f} EUR)', '',
            '| id | item | reference / example | qty | unit EUR (est.) | price basis | compatibility | uncertainty |',
            '|---|---|---|---|---|---|---|---|']
    for r in sel:
        out.append('| ' + ' | '.join([r['id'], r['item'], r['reference / example part'], r['qty'],
                                      f"{r['unit_eur_min']}–{r['unit_eur_max']}", r['price_basis'],
                                      r['compatibility'], r['uncertainty']]).replace('\n', ' ') + ' |')
    out.append('')
out += ['The spread of the essential total comes mostly from E4 (non-certified vs certified temperature limiter) '
        'and H1 (regional price of the Sprite kit).', '']
open(os.path.join(HERE, 'bom.md'), 'w').write('\n'.join(out))
print('\n'.join(l for l in out if l.startswith('##')))
