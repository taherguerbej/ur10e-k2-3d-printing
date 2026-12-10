"""Figures from recorded data only. Blue = robot, orange = extruder, grey = plan, aqua = third series."""
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt                                      # noqa: E402
import numpy as np                                                   # noqa: E402
from matplotlib.colors import LinearSegmentedColormap                # noqa: E402

from analysis import CRITERIA, SPM, phases, rms, windows             # noqa: E402

ROB, EXT, THIRD, REF, INK, INK2 = '#257de0', '#f47230', '#00b894', '#9a9a9a', '#191919', '#666666'
DIV = LinearSegmentedColormap.from_list('div', ['#257de0', '#ececec', '#ec4647']); SEQ = LinearSegmentedColormap.from_list('seq', ['#ffffff', '#8fbcf0', '#257de0', '#0b3c78'])
plt.rcParams.update({'font.size': 9, 'axes.spines.top': False, 'axes.spines.right': False, 'axes.edgecolor': '#c8c8c8', 'axes.labelcolor': INK2, 'xtick.color': INK2, 'ytick.color': INK2, 'text.color': INK, 'axes.grid': True, 'grid.color': '#ececec', 'grid.linewidth': .8, 'axes.axisbelow': True,
                     'axes.titlesize': 9.5, 'axes.titleweight': 'bold', 'axes.titlelocation': 'left', 'legend.frameon': False, 'legend.fontsize': 8.5, 'figure.dpi': 130, 'lines.linewidth': 1.4})


def save(fig, f): fig.tight_layout(); fig.savefig(f, facecolor='white'); plt.close(fig)


def speed(R, w=7):
    d = np.linalg.norm(np.gradient(R.x, axis=0), axis=1) / np.gradient(R.t); return np.convolve(d, np.ones(w) / w, 'same')


def rate(R, t, w=.02): return (R.filament(t + w / 2) - R.filament(t - w / 2)) / w


def placement(R, lo=.02):
    p = R.p; r = np.interp(R.tau, p.t, np.gradient(p.e, p.s + 1e-12 * np.arange(len(p.s)))); k = R.inside & R.moving & R.clear & (R.mode == 'print') & (r > lo); y = np.full(len(R.t), np.nan); y[k] = (R.e - np.interp(R.tau, p.t, p.e))[k] / r[k]; return y


def detail(R, a, b, title, f):
    """Reference, robot and extruder over a short interval."""
    p = R.p; k = (R.t > a) & (R.t < b); m = (p.t > a - .02) & (p.t < b + .02); t = np.arange(a, b, .002); F, ax = plt.subplots(4, 1, figsize=(9, 8.2), sharex=True, height_ratios=[1.2, 1.2, 1, 1])
    ax[0].plot(p.t[m], p.v[m], color=REF, lw=3, label='plan'); ax[0].plot(R.t[k], speed(R)[k], color=ROB, label='executed by the simulated UR10e'); ax[0].set_ylabel('tool speed [mm/s]'); ax[0].set_title(title); ax[0].legend(loc='upper left', ncols=2); ax[0].margins(y=.25)
    ax[1].step(p.t[m][1:], np.diff(p.e[m]) / np.diff(p.t[m]), where='pre', color=REF, lw=3, label='plan'); ax[1].plot(t, rate(R, t), color=EXT, label='decoded Klipper steps (20 ms average)'); ax[1].set_ylabel('filament [mm/s]'); ax[1].legend(loc='lower left', ncols=2); ax[1].margins(y=.15)
    ax[2].plot(R.t[k], (np.interp(R.tau, p.t, p.s) - np.interp(R.t, p.t, p.s))[k] * np.where(R.moving[k], 1, np.nan), color=ROB); ax[2].set_ylabel('tool ahead (+) or\nbehind plan [mm]'); ax[2].axhline(0, color=REF, lw=.8)
    ax[3].plot(R.t[k], placement(R)[k], color=EXT); ax[3].axhline(CRITERIA['placement_mm'], color=INK2, lw=.8, ls='--'); ax[3].axhline(-CRITERIA['placement_mm'], color=INK2, lw=.8, ls='--'); ax[3].set_ylabel('material placed ahead (+)\nor behind [mm]'); ax[3].text(b, CRITERIA['placement_mm'], ' limit', va='bottom', ha='right', color=INK2, fontsize=8); ax[3].set_xlabel('time since planned start [s]')
    save(F, f)


def whole(R, M, name, f):
    p = R.p; y = placement(R); W = windows(R, 2.0); ok = W['mm'] > 1.6; F, ax = plt.subplots(3, 1, figsize=(9, 6.4), sharex=True); c = CRITERIA['placement_mm']
    ax[0].plot(R.t[::5], y[::5], '.', ms=1, color=EXT, rasterized=True); [ax[0].axhline(s * c, color=INK2, lw=.8, ls='--') for s in (1, -1)]; ax[0].set_ylabel('placement error [mm]'); ax[0].set_title(f'{name}: material placed ahead (+) or behind the planned spot; dashed = half a bead width'); ax[0].set_ylim(-.4, .4)
    ax[1].plot(W['t'][ok], 100 * (W['act'] / W['ref'] - 1)[ok], '.', ms=2, color=ROB, rasterized=True); ax[1].set_ylabel('local flow error [%]'); ax[1].set_title('Filament per 2 mm of executed path against the plan'); ax[1].set_ylim(-15, 15)
    V = windows(R, 1.0); ax[2].plot(V['t'], 1e3 * np.cumsum(V['act'] - V['ref']), color=EXT); ax[2].set_ylabel('cumulative error\n[0.001 mm filament]'); ax[2].set_title(f"Cumulative filament error (total {p.meta['net_filament_mm']:.1f} mm; one motor step is {1e3 / SPM:.1f})"); ax[2].set_xlabel('time since planned start [s]')
    save(F, f)


def deposit(G, R, name, f, layer=0):
    real, ideal, tri, region, A, B = G; from deposition import H, section; e = [real.lo[0], real.lo[0] + real.thick.shape[2] * .05, real.lo[1], real.lo[1] + real.thick.shape[1] * .05]; T = section(tri, (layer + .5) * H, real.lo, real.thick.shape[1:]); d = real.thick[layer] - ideal.thick[layer]
    wide = (e[1] - e[0]) / (e[3] - e[2]) > 1.4; F, ax = plt.subplots(*((2, 1) if wide else (1, 2)), figsize=(8, 7.4) if wide else (10, 5))
    i = ax[0].imshow(real.thick[layer], origin='lower', extent=e, cmap=SEQ, vmin=0, vmax=.45, interpolation='nearest'); ax[0].contour(T, levels=[.5], extent=e, colors=[EXT], linewidths=1); ax[0].set_title(f'{name}, layer {layer + 1}: thickness (orange: CAD)'); F.colorbar(i, ax=ax[0], label='mm', shrink=.8)
    i = ax[1].imshow(d, origin='lower', extent=e, cmap=DIV, vmin=-.15, vmax=.15, interpolation='nearest'); ax[1].set_title('Executed minus planned thickness'); F.colorbar(i, ax=ax[1], label='mm', shrink=.8)
    [(a.grid(False), a.set_xlabel('x [mm]'), a.set_ylabel('y [mm]')) for a in ax]; save(F, f)


def start(files, f):
    F, ax = plt.subplots(1, 2, figsize=(9.5, 3.9)); rng = np.random.default_rng(1); names = []
    for n, (lab, g) in enumerate(files):
        r = json.loads(Path(g).read_text()); names.append(lab)
        for a, k in zip(ax, ('immediate', 'scheduled')):
            o = [1e3 * (x['robot_start_s'] - x['extruder_start_s']) for x in r[k]['runs']]; a.plot(o, n + rng.uniform(-.15, .15, len(o)), 'o', ms=5, color=ROB, mec='white', mew=.6); a.plot([np.mean(o)] * 2, [n - .3, n + .3], color=INK, lw=2); a.text(1.02, n, f'{np.mean(o):+.1f} ± {np.std(o, ddof=1):.1f} ms', transform=a.get_yaxis_transform(), va='center', fontsize=8.5)
    for a, k in zip(ax, ('Both commands sent at once', 'Start time given 3 s ahead')): a.set_title(k); a.set_yticks(range(len(names)), names if a is ax[0] else [''] * len(names)); a.set_ylim(len(names) - .5, -.5); a.set_xlabel('robot start minus extruder start [ms]'); a.axvline(0, color=REF, lw=.8)
    save(F, f)


def strategies(runs, f, title):
    F, ax = plt.subplots(2, 1, figsize=(9, 5.8), sharex=True); C = dict(S1=EXT, S2=ROB, S3=THIRD); L = dict(S1='S1 open loop', S2='S2 stop both', S3='S3 adaptive (experiment)')
    for n, R in runs:
        y = placement(R); j = np.flatnonzero(np.isfinite(y)); ax[1].plot(R.t[j], y[j], '.', ms=2.5, color=C[n], label=L[n]); i = R.t < (R.t[R.inside][-1] + .5); ax[0].plot(R.t[i], R.tau[i] - R.t[i], color=C[n], label=L[n])
    ax[0].set_ylabel('tool behind plan [s]'); ax[0].set_title(title); ax[0].legend(); ax[1].set_ylabel('material ahead (+) or\nbehind its place [mm]'); ax[1].axhspan(-.225, .225, color='#e6e6e6', zorder=0); ax[1].text(.995, .225, 'allowed ±0.225 mm', ha='right', va='bottom', transform=ax[1].get_yaxis_transform(), fontsize=8, color=INK2); ax[1].set_xlabel('time since planned start [s]'); ax[1].legend(loc='upper left', markerscale=3); save(F, f)


def faults(M, f, title):
    """Time from the fault to its detection and to standstill; filament beyond the stop point."""
    skip = ('operator_abort', 'feedback_latency_50ms')                # no fault to detect; tolerated until the PC paused
    N = [n for n in M if M[n].get('detection_ms') is not None and M[n].get('detected_s', -1) > 0 and M[n]['code'] and n not in skip]; N.sort(key=lambda n: -M[n]['detection_ms']); y = np.arange(len(N))
    F, ax = plt.subplots(1, 2, figsize=(10, .33 * len(N) + 1.7), sharey=True, width_ratios=[1.7, 1]); d = np.array([M[n]['detection_ms'] for n in N]); s = np.array([max(M[n]['robot_stopped_after_detection_ms'] or 0, M[n]['last_step_after_detection_ms'] or 0) for n in N])
    for i in y:
        if s[i] > 5: ax[0].plot([d[i], d[i] + s[i]], [i, i], color='#c8c8c8', lw=2, zorder=1)
    seen = s > 5; ax[0].plot(d, y, 'o', ms=7, color=ROB, label='detected'); ax[0].plot((d + s)[seen], y[seen], 'D', ms=6, color=EXT, label='both machines still'); ax[0].set_xscale('log'); ax[0].set_xlim(6, 2e4)
    ax[0].set_xticks([10, 100, 1000, 10000], ['10 ms', '100 ms', '1 s', '10 s']); ax[0].set_xlabel('time after the fault (logarithmic)'); ax[0].set_yticks(y, [M[n]['scenario'] for n in N]); ax[0].legend(loc='upper right'); ax[0].set_title(title, fontsize=9.5)
    r = [M[n].get('residual_extrusion_mm') or 0 for n in N]; ax[1].barh(y, r, .55, color=EXT); ax[1].axvline(0, color=REF, lw=.8); [ax[1].text(max(v, 0) + .015, i, f'{v:+.3f}', va='center', fontsize=8) for i, v in enumerate(r)]; ax[1].set_xlabel('filament too much (+) or too little [mm]'); ax[1].set_title('At the stop point'); ax[1].margins(x=.18); save(F, f)


def flow(Ms, f):
    """Local flow error by phase of the motion, all parts."""
    K = ['constant speed', 'acceleration', 'deceleration', 'corner', 'short_segments']; F, ax = plt.subplots(figsize=(8, 3.6)); C = [ROB, EXT, THIRD]
    for i, (n, M) in enumerate(Ms.items()):
        v = [M['local_flow_percent'][k].get('p95', np.nan) for k in K]; x = np.arange(len(K)) + (i - 1) * .27; ax.bar(x, v, .24, color=C[i], label=n); [ax.text(a, b + .15, f'{b:.1f}', ha='center', fontsize=8) for a, b in zip(x, v) if b == b]
    ax.axhline(5, color=INK2, lw=.8, ls='--'); ax.set_xticks(range(len(K)), [k.replace('_', ' ') for k in K]); ax.set_ylabel('95 % of 1 mm pieces are below [%]'); ax.set_title('Local flow error by kind of motion; dashed = limit 5 %'); ax.legend(ncols=3); ax.grid(axis='x', visible=False); save(F, f)
