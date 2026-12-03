#!/usr/bin/env python3
"""Score configurable 220 mm bed rectangles against the existing UR10e sampled reach map.

This is a coarse placement screen only: the source map has 50 mm point samples, no cell obstacles,
and does not validate continuous trajectories or cable motion.
"""
import argparse
import csv
import json
from pathlib import Path
import numpy as np
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_MAP = ROOT / 'results/head_comparison/2026-12-03_workspace/sprite_pro_axial.json'


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--map', type=Path, default=DEFAULT_MAP)
    ap.add_argument('--out', type=Path, default=ROOT / 'results/printing_cell/placement')
    ap.add_argument('--sizes', type=float, nargs='+', default=[0.22, 0.235, 0.30],
                    help='square bed edge dimensions to screen [m]')
    ap.add_argument('--step', type=float, default=0.05, help='candidate centre spacing [m]')
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    reach = json.loads(args.map.read_text())['reach']
    xs, ys = np.asarray(reach['xs']), np.asarray(reach['ys'])
    valid = np.asarray(reach['per_tilt']['0']['grid'], dtype=bool)[0]
    by_size = {}
    for size in args.sizes:
        candidates = []
        half = size / 2
        # Each candidate is checked at the source-map lattice points that lie inside the bed footprint.
        cx0 = np.ceil((xs.min()+half)/args.step) * args.step
        cy0 = np.ceil((ys.min()+half)/args.step) * args.step
        cx1 = np.floor((xs.max()-half)/args.step) * args.step
        cy1 = np.floor((ys.max()-half)/args.step) * args.step
        for cy in np.arange(cy0, cy1+1e-8, args.step):
            for cx in np.arange(cx0, cx1+1e-8, args.step):
                ix = np.where((xs >= cx-half-1e-8) & (xs <= cx+half+1e-8))[0]
                iy = np.where((ys >= cy-half-1e-8) & (ys <= cy+half+1e-8))[0]
                sample = valid[np.ix_(iy, ix)]
                candidates.append((float(cx), float(cy), float(sample.mean()), int(sample.sum()), int(sample.size)))
        candidates.sort(key=lambda c: (-c[2], abs(c[0]), abs(c[1]+0.70)))
        by_size[size] = candidates
    with (args.out/'candidate_scores.csv').open('w', newline='') as f:
        w = csv.writer(f); w.writerow(['bed_edge_m','center_x_m','center_y_m','sampled_vertical_reach_fraction','reachable_sample_points','sample_points'])
        for size, candidates in by_size.items():
            for c in candidates: w.writerow([size, *c])
    data = {'source': str(args.map.relative_to(ROOT)), 'source_grid_spacing_m': 0.05,
            'bed_sizes_m': args.sizes, 'candidate_spacing_m': args.step,
            'warning': 'sampled point screen from prior map; static cell obstacles and trajectories not evaluated',
            'top_candidates_by_size': {str(size): [dict(center_x_m=c[0], center_y_m=c[1], fraction=c[2],
                                    reachable_points=c[3], sample_points=c[4]) for c in candidates[:20]]
                                       for size, candidates in by_size.items()}}
    (args.out/'candidate_scores.json').write_text(json.dumps(data, indent=2)+'\n')
    fig, ax = plt.subplots(figsize=(10, 7))
    X, Y = np.meshgrid(xs, ys)
    ax.scatter(X[valid], Y[valid], s=9, c='#288b73', label='sampled reachable vertical nozzle pose')
    ax.scatter(X[~valid], Y[~valid], s=5, c='#dddddd', label='unreachable / rejected sample')
    size = 0.22
    half = size / 2
    candidates = by_size[size]
    chosen = next((c for c in candidates if abs(c[0]) < 1e-7 and abs(c[1]+0.70) < 1e-7), None)
    for cx, cy, fraction, *_ in candidates:
        if fraction >= 0.98:
            ax.add_patch(Rectangle((cx-half, cy-half), size, size, fill=False,
                                   lw=0.7, ec='#6494b3', alpha=0.22))
    if chosen:
        ax.add_patch(Rectangle((chosen[0]-half, chosen[1]-half), size, size,
                               fill=False, lw=2.5, ec='#d35400', label='candidate: (0, −0.70) m'))
    ax.set(xlabel='base_link x [m]', ylabel='base_link y [m]', title='220 mm bed placement screen — Sprite Pro axial')
    ax.set_aspect('equal'); ax.grid(True, alpha=.2); ax.legend(loc='lower left', fontsize=8)
    ax.text(.01, .99, '50 mm source samples; bed collision checked in prior model.\nNo enclosure, spool, cable or continuous paths.',
            transform=ax.transAxes, ha='left', va='top', fontsize=8,
            bbox=dict(boxstyle='round', fc='white', alpha=.85, ec='#bbbbbb'))
    fig.tight_layout(); fig.savefig(args.out/'bed_placement_screen.png', dpi=180); plt.close(fig)
    print('Top candidates by bed size: ' + '; '.join(
        f'{size:.3f}m {by_size[size][0]}' for size in args.sizes) +
        f'; proposed 0.220 m bed at (0,-0.70): {chosen}; output={args.out}')


if __name__ == '__main__':
    main()
