#!/usr/bin/env python3
"""Figure for the offline X/E synchronization study. Usage: plot_xe_sync_study.py STUDY_DIR OUT.png"""
import json, sys
from pathlib import Path
import numpy as np
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
d = Path(sys.argv[1]); C = json.loads((d / 'metrics.json').read_text())['cases']
INK, INK2, GRID = '#191919', '#666666', '#e7e7e7'
BLUE, ORANGE, AQUA = '#257de0', '#f47230', '#00b894'
plt.rcParams.update({'font.size': 9, 'text.color': INK, 'axes.labelcolor': INK2, 'xtick.color': INK2,
                     'ytick.color': INK2, 'axes.edgecolor': '#c2c2c2', 'axes.spines.top': False,
                     'axes.spines.right': False, 'axes.grid': True, 'grid.color': GRID, 'axes.axisbelow': True})
fig, ax = plt.subplots(1, 3, figsize=(13, 4.1))
series = [('baseline', BLUE, '40 ms samples, as converted', 'o'), ('sample_10ms', ORANGE, '10 ms samples', 's'),
          ('rests_compensated', AQUA, '40 ms samples, rests shortened', '^')]
a = ax[0]
for k, c, lab, mk in series:
    s = C[k]['strokes']
    a.plot([q['t_ref_end'] for q in s], [q['end_err_ms'] for q in s], color=c, lw=2, marker=mk, ms=3.5, label=lab)
    a.annotate('%.1f ms' % s[-1]['end_err_ms'], (s[-1]['t_ref_end'], s[-1]['end_err_ms']), xytext=(5, -3),
               textcoords='offset points', fontsize=8.5)
a.set(xlabel='reference time (s)', ylabel='stroke end, Klipper minus robot (ms)', xlim=(0, 84), ylim=(-4, 108))
a.set_title('Timing error at each stroke end', loc='left', fontsize=10, fontweight='bold'); a.legend(frameon=False, fontsize=8, loc='upper left')
a = ax[1]
s = [q for q in C['baseline']['strokes'] if q['mode'] == 'circle'][-1]; t0 = s['t_ref_start']
z = np.load(d / 'work/baseline/m.npz'); zc = np.load(d / 'work/rests_compensated/m.npz')
w = (z['t'] > t0 - .1) & (z['t'] < t0 + .9); e0 = z['e_ref'][w][0]
a.plot(z['t'][w] - t0, (z['e_ref'][w] - e0) * 1e3, color=INK, lw=3.5, alpha=.28, label='robot reference')
a.plot(z['t'][w] - t0, (z['e_klipper'][w] - e0) * 1e3, color=BLUE, lw=2, label='as converted')
w2 = (zc['t'] > t0 - .1) & (zc['t'] < t0 + .9)
a.plot(zc['t'][w2] - t0, (zc['e_klipper'][w2] - e0) * 1e3, color=AQUA, lw=1.6, ls=(0, (4, 2)), label='rests shortened')
a.set(xlabel='time after the reference start of the last circle (s)', ylabel='filament fed since then (µm)')
a.set_title('Filament feed, start of the last stroke', loc='left', fontsize=10, fontweight='bold'); a.legend(frameon=False, fontsize=8)
a = ax[2]
acc = [200, 500, 1000, 3000, 10000]; key = ['accel_200', 'accel_500', 'accel_1000', 'baseline', 'accel_10000']
y = [C[k]['print_end_err_ms']['last'] for k in key]
g = np.geomspace(150, 13000, 50)
a.plot(g, C['baseline']['predicted_lag_ms'] * 3000 / g, color=INK2, lw=1.2, label='closed form: sum of Δv²/(2 a v)')
a.plot(acc, y, 'o', color=BLUE, ms=8, mec='white', mew=1.5, label='Klipper plan')
for q, v in zip(acc, y): a.annotate('%.0f' % v, (q, v), xytext=(6, 5), textcoords='offset points', fontsize=8.5)
a.set(xscale='log', yscale='log', xlabel='Klipper max_accel (mm/s²)', ylabel='accumulated lag after 73 s (ms)')
a.set_title('Effect of the acceleration limit', loc='left', fontsize=10, fontweight='bold'); a.legend(frameon=False, fontsize=8)
fig.text(.008, .012, 'Offline schedule only: stock K2 firmware dictionary, three-layer trajectory, perfect common start assumed. '
         'No hardware, motor response or robot/Klipper clock error is included.', fontsize=8, color=INK2)
fig.tight_layout(rect=(0, .04, 1, 1)); fig.savefig(sys.argv[2], dpi=140)
