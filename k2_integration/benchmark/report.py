#!/usr/bin/env python3
"""Numbers, figures and comparison table from the recorded runs (no simulation here).

  report.py RUNS_DIR OUT_DIR [--faults faults.json] [--strategy DIR] [--start FILE=LABEL ...]"""
import argparse, gc, json, sys                                        # noqa: E401
from pathlib import Path
import numpy as np
K2 = Path(__file__).resolve().parent; sys.path[:0] = [str(K2)]
import figures as F                                                   # noqa: E402
from analysis import CRITERIA, Run, metrics                           # noqa: E402
from deposition import geometry                                       # noqa: E402

NAMES = dict(square='Square, 1 layer', cube='Hollow cube', towers='Two towers', representative='Curves and flow changes')


def interval(R):
    """About 5 s that contain a wall with corners, the retraction, the travel and the priming after it."""
    p = R.p; n = [m for m in p.meta['moves'] if m['kind'] == 'prime' and m['length_mm'] < 1e-9]; m = n[min(len(n) - 1, max(1, len(n) // 3))]; t = p.t[np.flatnonzero(p.op == m['op'])[0]]; return max(0.0, t - 3.4), min(p.duration, t + 2.2)


def table(M, G):
    P = list(M); f = lambda x, d=2: f'{x:,.{d}f}'; row = lambda n, g: f'| {n} | ' + ' | '.join(g(M[p], G.get(p)) for p in P) + ' |'                       # noqa: E731
    T = ['| | ' + ' | '.join(NAMES.get(p, p) for p in P) + ' |', '|---|' + '---|' * len(P),
         row('Final state', lambda m, g: m['state']), row('Duration, s', lambda m, g: f(m['duration_s'], 0)), row('Filament planned / generated, mm', lambda m, g: f"{f(m['filament_requested_mm'])} / {f(m['filament_generated_mm'])}"), row('Motor steps', lambda m, g: f"{m['steps']:,}"),
         row('Final filament error, mm (limit %.2f)' % CRITERIA['final_filament_mm'], lambda m, g: f(m['final_filament_error_mm'], 4)), row('Largest cumulative error, mm', lambda m, g: f(m['cumulative_filament_error']['max_mm'], 4)),
         row('Distance from the path, rms / max while depositing, mm (limit %.2f)' % CRITERIA['path_error_mm'], lambda m, g: f"{f(m['path_error_mm']['rms'], 3)} / {f(m['path_error_mm']['max_deposit'], 3)}"), row('Robot time error above 5 mm/s, mean / sd / p95, ms', lambda m, g: ' / '.join(f(m['robot_time_error_ms'][k], 1) for k in ('mean', 'sd', 'p95'))),
         row('**Placement error, rms / p95 / max, mm** (limit %.3f)' % CRITERIA['placement_mm'], lambda m, g: ' / '.join(f(m['placement_mm'][k], 3) for k in ('rms', 'p95', 'max'))), row('Local flow, 95 % of 1 mm pieces, % (limit 5)', lambda m, g: f(m['local_flow_percent']['all']['p95'], 1)), row('the same for 2 mm / 5 mm pieces, %', lambda m, g: f"{f(m['local_flow_percent_2mm_pieces']['p95'], 1)} / {f(m['local_flow_percent_5mm_pieces']['p95'], 1)}"),
         row('Flow p95 at constant speed / accelerating / braking / corner, %', lambda m, g: ' / '.join(f(m['local_flow_percent'][k].get('p95', float('nan')), 1) for k in ('constant speed', 'acceleration', 'deceleration', 'corner'))), row('Retractions / primings', lambda m, g: f"{m.get('retract', {}).get('n', 0)} / {m.get('prime', {}).get('n', 0)}"),
         row('Largest retraction / priming amount error, mm', lambda m, g: f"{f(m['retract']['largest_amount_error_mm'], 4)} / {f(m['prime']['largest_amount_error_mm'], 4)}" if 'retract' in m and 'prime' in m else '–'), row('Local flow p95 from the robot alone / the extruder alone, %', lambda m, g: f"{f(m['local_flow_parts_percent']['robot alone']['p95'], 1)} / {f(m['local_flow_parts_percent']['extruder alone']['p95'], 1)}"), row('Placement error from the robot alone / the extruder alone, rms, mm', lambda m, g: f"{f(m['placement_parts_mm']['robot_rms'], 3)} / {f(m['placement_parts_mm']['extruder_rms'], 3)}"), row('Filament moved during travel, away from its ends, planned / executed, mm', lambda m, g: f"{f(m['travel']['filament_planned_mm'], 3)} / {f(m['travel']['filament_moved_mm'], 3)}"),
         row('Start error, robot / extruder, ms (limit 10)', lambda m, g: f"{f(m['start_offset_robot_ms'], 1)} / {f(m['start_offset_extruder_ms'], 1)}"), row('Robot drift over the part, ms', lambda m, g: f(m['drift_ms'], 1)), row('Klipper schedule error, ms', lambda m, g: f(m['klipper_schedule_error_ms'], 2)), row('Steps reach the board before execution, min / max, ms', lambda m, g: f"{f(m['steps_arrive_before_execution_ms']['min'], 0)} / {f(m['steps_arrive_before_execution_ms']['max'], 0)}")]
    if any(p in G for p in P):
        h = lambda a: (lambda m, g: a(g) if g else '–')               # noqa: E731
        T += [row('Part volume: CAD / planned / deposited, mm³', h(lambda g: ' / '.join(f(x, 1) for x in (g['cad_volume_mm3'], g['planned']['part_volume_mm3'], g['executed']['part_volume_mm3'])))), row('Height: CAD / deposited, mm', h(lambda g: f"{f(g['height_mm']['cad'], 1)} / {f(g['height_mm']['deposited'], 1)}")), row('Overlap with the CAD section, planned / deposited', h(lambda g: f"{f(g['planned']['overlap'], 3)} / {f(g['executed']['overlap'], 3)}")),
              row('Outline against CAD, mean / p95 / max, mm', h(lambda g: ' / '.join(f(g['executed'][k], 3) for k in ('outline_mean_mm', 'outline_p95_mm', 'outline_max_mm')))), row('Material moved by execution errors, %', h(lambda g: f(g['execution_effect']['moved_percent'], 1))), row('Outline shift by execution errors, mm', h(lambda g: f(g['execution_effect']['outline_shift_mm'], 3)))]
    return '\n'.join(T)


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('runs', type=Path); ap.add_argument('out', type=Path); ap.add_argument('--faults', type=Path); ap.add_argument('--strategy', type=Path); ap.add_argument('--start', nargs='*', default=[])
    a = ap.parse_args(); a.out.mkdir(parents=True, exist_ok=True); Ms, Gs = {}, {}
    for n in NAMES:
        d = a.runs / n
        if not (d / 'record.npz').exists(): continue
        R = Run(d); M = metrics(R); Ms[n] = M; stl = K2 / f'cad/{n}.stl'; t = interval(R); F.detail(R, *t, f'{NAMES[n]}: wall, retraction, travel, priming', a.out / f'{n}_detail.png'); F.whole(R, M, NAMES[n], a.out / f'{n}_whole.png')
        if stl.exists(): Gs[n], G = geometry(R, stl); M['geometry'] = Gs[n]; F.deposit(G, R, NAMES[n], a.out / f'{n}_deposit.png', layer=min(R.p.meta['layers'] - 1, 5)); del G
        (a.out / f'{n}_metrics.json').write_text(json.dumps(M, indent=1) + '\n'); print(n, M['state'], {k: ('ok' if x <= y else 'NOT MET', round(x, 4), y) for k, (x, y) in M['checks'].items()}, flush=True); del R; gc.collect()
    if Ms: F.flow({NAMES[n]: m for n, m in Ms.items()}, a.out / 'flow_by_phase.png'); (a.out / 'comparison.md').write_text(table(Ms, Gs) + '\n'); print(table(Ms, Gs))
    if a.faults: F.faults(json.loads(a.faults.read_text()), a.out / 'faults.png', 'Fault to detection and standstill (simulation)')
    if a.strategy:
        from k2_execution.plan import Plan
        p = Plan.load(a.strategy / 'plan')
        for s in (80, 50): F.strategies([(k, Run(a.strategy / f'{k}_{s}', p)) for k in ('S1', 'S2', 'S3')], a.out / f'strategies_{s}.png', f'Robot speed falls to {s} % for 5 s (13.1 to 18.1 s)')
    if a.start: F.start([(x.split('=')[1], x.split('=')[0]) for x in a.start], a.out / 'start.png')
