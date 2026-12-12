#!/usr/bin/env python3
"""Figures de résultats du rapport, recalculées depuis les enregistrements bruts (aucune simulation ici).

  make_figures.py CAMPAGNE SORTIE    CAMPAGNE : dossier results_2026-12-11_fixes/campaign ; le dépôt k2_integration fournit les outils d'analyse."""
import json, sys                                                      # noqa: E401
from pathlib import Path
import numpy as np
C, O = Path(sys.argv[1]), Path(sys.argv[2]); ROOT = Path(sys.argv[3] if len(sys.argv) > 3 else '/home/guerbej/Projet_3A/k2-integration-worktree'); K = ROOT / 'k2_integration'; sys.path.insert(0, str(K / 'benchmark')); O.mkdir(parents=True, exist_ok=True)
import figures as F                                                   # noqa: E402
from analysis import Run, SPM, windows, CRITERIA                      # noqa: E402
from robot_sampling import repeats                                    # noqa: E402
from deposition import geometry, section, H                           # noqa: E402
plt = F.plt; ROB, EXT, VER, GR, INK2 = '#1d5fa8', '#e0631c', '#2e8b57', '#9a9a9a', '#555555'
plt.rcParams.update({'font.size': 10, 'font.family': 'DejaVu Sans', 'axes.titlesize': 10.5, 'legend.fontsize': 9.5, 'axes.unicode_minus': False, 'pdf.fonttype': 42})
NOM = dict(square='Carré', cube='Cube creux', towers='Deux tours', representative='Courbes')
fr = lambda x, d=1: f'{x:.{d}f}'.replace('.', ',')                    # noqa: E731
def save(f, n): f.tight_layout(); f.savefig(O / f'{n}.pdf', dpi=220, facecolor='white'); plt.close(f); print(n, flush=True)      # noqa: E704


def comma(a, axis='both'):
    from matplotlib.ticker import FuncFormatter; f = FuncFormatter(lambda x, p: f'{x:g}'.replace('.', ','))
    if axis in ('both', 'x'): a.xaxis.set_major_formatter(f)
    if axis in ('both', 'y'): a.yaxis.set_major_formatter(f)


def theorie():
    h, w, d = .3, .45, 1.75; A = h * (w - h * (1 - np.pi / 4)); Af = np.pi / 4 * d * d; v = np.linspace(0, 40, 100); f, ax = plt.subplots(1, 2, figsize=(9, 3.3))
    ax[0].plot(v, v * A / Af, color=EXT); ax[0].plot(v, v * h * w / Af, color=GR, ls='--'); ax[0].text(39, 1.35, 'cordon arrondi\n(trancheur)', color=EXT, ha='right', va='top', fontsize=9); ax[0].text(27, 1.78, 'rectangle\n(approximation)', color=INK2, ha='right', va='center', fontsize=9)
    ax[0].set_xlabel('vitesse de la buse [mm/s]'); ax[0].set_ylabel('vitesse du filament [mm/s]'); ax[0].set_title('Vitesse du filament'); ax[1].plot(v, v * A / Af * SPM, color=ROB); ax[1].set_xlabel('vitesse de la buse [mm/s]'); ax[1].set_ylabel('fréquence des pas [pas/s]'); ax[1].set_title('Fréquence des pas du moteur')
    for x in (15, 20, 30): ax[1].plot(x, x * A / Af * SPM, 'o', color=ROB); ax[1].annotate(f'{x * A / Af * SPM:.0f}', (x, x * A / Af * SPM), xytext=(-6, 6), textcoords='offset points', ha='right', fontsize=9)
    comma(ax[0]); save(f, 'debit_theorique'); print('A', A, 'E/mm', A / Af, [(x, round(x * A / Af, 3), round(x * A / Af * SPM), round(x * A, 2)) for x in (5, 10, 15, 20, 30)])


def interval(R):
    p = R.p; n = [m for m in p.meta['moves'] if m['kind'] == 'prime' and m['length_mm'] < 1e-9]; m = n[min(len(n) - 1, max(1, len(n) // 3))]; t = p.t[np.flatnonzero(p.op == m['op'])[0]]; return max(0., t - 3.4), min(p.duration, t + 2.2)


def detail(R, a, b, n, marks=True):
    p = R.p; k = (R.t > a) & (R.t < b); m = (p.t > a - .02) & (p.t < b + .02); t = np.arange(a, b, .002); f, ax = plt.subplots(4, 1, figsize=(9, 8.0), sharex=True, height_ratios=[1.2, 1.2, 1, 1])
    ax[0].plot(p.t[m], p.v[m], color=GR, lw=3, label='plan commun'); ax[0].plot(R.t[k], F.speed(R)[k], color=ROB, label='UR10e simulé (URSim)'); ax[0].set_ylabel('vitesse buse\n[mm/s]'); ax[0].legend(loc='upper left', ncols=2); ax[0].margins(y=.28)
    ax[1].step(p.t[m][1:], np.diff(p.e[m]) / np.diff(p.t[m]), where='pre', color=GR, lw=3, label='plan commun'); ax[1].plot(t, F.rate(R, t), color=EXT, label='pas de Klipper décodés'); ax[1].set_ylabel('filament\n[mm/s]'); ax[1].legend(loc='lower left', ncols=2); ax[1].margins(y=.25)
    ax[2].plot(p.t[m], p.e[m] - p.e[m][0], color=GR, lw=3); ax[2].plot(t, R.filament(t) - np.interp(p.t[m][0], p.t, p.e), color=EXT); ax[2].set_ylabel('filament\ncumulé [mm]')
    ax[3].plot(R.t[k], F.placement(R)[k], color=VER); [ax[3].axhline(s * CRITERIA['placement_mm'], color=INK2, lw=.9, ls='--') for s in (1, -1)]; ax[3].text(b, .235, 'limite ±0,225 mm', ha='right', va='bottom', color=INK2, fontsize=8.5); ax[3].set_ylim(-.32, .34); ax[3].set_ylabel('erreur de\nplacement [mm]'); ax[3].set_xlabel('temps depuis le départ prévu [s]')
    if marks:
        for q in p.meta['moves']:
            i = np.flatnonzero(p.op == q['op'])
            if q['kind'] not in ('prime', 'retract', 'wipe', 'travel') or not len(i): continue
            u, v = p.t[max(i[0] - 1, 0)], p.t[i[-1]]
            if v < a or u > b: continue
            for x in ax: x.axvspan(max(u, a), min(v, b), color={'travel': '#eef1f5', 'prime': '#d9f0e2'}.get(q['kind'], '#fde6d4'), zorder=0, lw=0)
    for x in ax: comma(x)
    ax[0].set_xlim(a, b); save(f, n)


def placement_all(R):
    f, ax = plt.subplots(3, 2, figsize=(9.4, 7.4), width_ratios=[1.25, 1])
    for i, n in enumerate(('square', 'cube', 'towers')):
        r = R[n]; y = F.placement(r); ax[i, 0].plot(r.t[::5], y[::5], '.', ms=1, color=VER, rasterized=True); [ax[i, 0].axhline(s * .225, color=INK2, lw=.9, ls='--') for s in (1, -1)]; ax[i, 0].set_ylim(-.3, .3); ax[i, 0].set_ylabel('erreur [mm]'); ax[i, 0].set_title(f'{NOM[n]} : erreur de placement')
        V = windows(r, 1.); ax[i, 1].plot(V['t'], 1e3 * np.cumsum(V['act'] - V['ref']), color=EXT, lw=1); ax[i, 1].axhline(0, color=GR, lw=.8); ax[i, 1].set_title(f'Filament cumulé (total {fr(r.p.meta["net_filament_mm"])} mm)'); ax[i, 1].set_ylabel('écart [µm]'); comma(ax[i, 0]); comma(ax[i, 1])
    [a.set_xlabel('temps depuis le départ prévu [s]') for a in ax[2]]; save(f, 'placement_et_filament')


def start():
    f, ax = plt.subplots(1, 2, figsize=(9.2, 3.1)); g = np.random.default_rng(1); L = [('URSim', 'start_ursim'), ('URSim, PC chargé', 'start_ursim_load'), ('robot fictif', 'start_mock')]
    for n, (lab, s) in enumerate(L):
        r = json.loads((C / f'start/{s}.json').read_text())
        for a, k in zip(ax, ('immediate', 'scheduled')):
            o = [1e3 * (x['robot_start_s'] - x['extruder_start_s']) for x in r[k]['runs']]; a.plot(o, n + g.uniform(-.15, .15, len(o)), 'o', ms=5, color=ROB, mec='white', mew=.6); a.plot([np.mean(o)] * 2, [n - .3, n + .3], color='k', lw=2); a.text(.02 if a is ax[0] else 1.0, n - .34, f'{fr(np.mean(o))} ± {fr(np.std(o, ddof=1))} ms', transform=a.get_yaxis_transform(), ha='left' if a is ax[0] else 'right', fontsize=9)
            print(lab, k, len(o), round(np.mean(o), 1), round(np.std(o, ddof=1), 1), round(min(o), 1), round(max(o), 1))
    for a, t in zip(ax, ('Commandes envoyées en même temps', 'Date de départ commune, 3 s à l’avance')): a.set_title(t); a.set_yticks(range(3), [x[0] for x in L] if a is ax[0] else [''] * 3); a.set_ylim(2.6, -.6); a.set_xlabel('départ robot − départ extrudeur [ms]'); a.axvline(0, color=GR, lw=.8)
    ax[0].set_xlim(-420, 15); ax[1].set_xlim(-11, 4); save(f, 'depart_commun')


def flow():
    S = json.loads((C / 'sampling.json').read_text())['parts']; f, ax = plt.subplots(figsize=(8.6, 3.2)); x = np.arange(4); v = [m['flow_recorded'] for m in S]; lo = np.array([min(m['flow_rebuilt']) for m in S]); hi = np.array([max(m['flow_rebuilt']) for m in S])
    ax.bar(x - .2, v, .34, color=[ROB if a <= 5 else '#c0392b' for a in v]); ax.bar(x + .2, hi - lo, .34, bottom=lo, color=VER)
    for i in range(4): ax.text(i - .2, v[i] + .12, fr(v[i]), ha='center', fontsize=9.5, bbox=dict(fc='white', ec='none', pad=.8), zorder=5); ax.text(i + .2, hi[i] + .12, f'{fr(lo[i])} à {fr(hi[i])}', ha='center', fontsize=9.5)
    ax.axhline(5, color=INK2, ls='--', lw=1); ax.text(-.47, 5.1, 'limite 5 %', color=INK2, fontsize=9); ax.set_xticks(x, [NOM[m['part']] for m in S]); ax.set_ylim(0, 7.4); ax.set_ylabel('erreur de débit, P95 [%]'); ax.grid(axis='x', visible=False)
    from matplotlib.patches import Patch; ax.legend(handles=[Patch(color=ROB, label='tel qu’enregistré'), Patch(color='#c0392b', label='tel qu’enregistré, limite dépassée'), Patch(color=VER, label='sans échantillons répétés (plage)')], loc='upper left', ncols=1, fontsize=8.5, bbox_to_anchor=(.1, 1.02)); save(f, 'debit_local')


def sawtooth(R):
    r = R['cube']; p = r.p; V = np.interp(r.tau, p.t, np.gradient(p.s, p.t)); te = 1e3 * (r.tau - (r.t + r.clock)); same = repeats(r); ok = r.inside & (r.mode == 'print') & (V > 14); i = np.flatnonzero(ok); run = max(np.split(i, np.flatnonzero(np.diff(i) > 1) + 1), key=len); k = run[40:40 + 200]
    f, ax = plt.subplots(figsize=(9, 2.9)); t = 1e3 * (r.t[k] - r.t[k[0]]); ax.plot(t, te[k], '-', color=ROB, lw=1); ax.plot(t, te[k], '.', color=ROB, ms=4, label='échantillon nouveau'); s = same[k]; ax.plot(t[s], te[k][s], 'o', color=EXT, ms=7, label='valeur répétée (identique à la précédente)')
    ax.set_xlabel('temps [ms]'); ax.set_ylabel('avance apparente\ndu bras [ms]'); ax.legend(loc='upper right', ncols=2); ax.margins(y=.3); comma(ax); save(f, 'echantillons_repetes')


def strategies():
    from k2_execution.plan import Plan
    p = Plan.load(C / 'strategy/plan'); f, ax = plt.subplots(1, 2, figsize=(9.4, 3.5)); Q = dict(S1=(EXT, 'S1 boucle ouverte'), S2=(ROB, 'S2 arrêt coordonné (retenu)'), S3=(VER, 'S3 adaptatif (essai)'))
    for a, s in zip(ax, (80, 50)):
        a.axvspan(13.1, 18.1, color='#f1f1f1', zorder=0); a.text(15.6, .985, f'robot à {s} %', transform=a.get_xaxis_transform(), ha='center', va='top', fontsize=9, color=INK2)
        for n, (c, l) in Q.items():
            r = Run(C / f'strategy/{n}_{s}', p); y = F.placement(r); j = np.flatnonzero(np.isfinite(y)); a.plot(r.t[j], y[j], '.', ms=2.5, color=c, label=l, zorder=4 if n == 'S2' else 3, rasterized=True)
        a.axhspan(-.225, .225, color='#bbbbbb', zorder=1); a.set_xlabel('temps [s]'); a.set_title(f'Vitesse réduite à {s} % pendant 5 s'); a.set_xlim(5, 26); comma(a)
    ax[0].set_ylabel('matière en avance (+) ou\nen retard (−) sur sa place [mm]'); ax[0].legend(loc='lower left', markerscale=4, fontsize=8.5); save(f, 'strategies')


FR = {'robot_start_50ms': 'robot parti 50 ms trop tard', 'robot_start_12ms': 'robot parti 12 ms trop tard', 'speed_80': 'vitesse du robot à 80 %', 'speed_50': 'vitesse du robot à 50 %', 'pause': 'pause inattendue du robot'}


def faults():
    M = json.loads((C / 'faults/faults_ursim.json').read_text()); tr = {'robot starts 50 ms late': 'robot parti 50 ms trop tard', 'robot starts 12 ms late': 'robot parti 12 ms trop tard', 'robot speed 80 %': 'vitesse du robot à 80 %', 'robot speed 50 %': 'vitesse du robot à 50 %', 'unexpected robot pause': 'pause inattendue du robot', 'External Control program stopped on the robot': 'programme External Control arrêté', 'network between driver and robot cut': 'réseau du robot coupé *', 'robot feedback 150 ms late from here on': 'retour du robot en retard de 150 ms *', 'Klipper host process frozen for 3 s': 'Klipper figé pendant 3 s', 'Klipper host process killed': 'Klipper tué *', 'serial link to the K2 board lost': 'liaison série de la carte perdue *', 'motor controller raises its fault line (PB12)': 'défaut du moteur (PB12)', 'invented motor that cannot follow more than 0.5 mm/s filament': 'moteur fictif saturé', 'filament sensor opens': 'fin de filament', 'heater stops working': 'chauffe en panne', 'thermistor wire breaks': 'fil de thermistance coupé'}
    N = [n for n in M if M[n].get('detection_ms') is not None and M[n].get('detected_s', -1) > 0 and M[n]['code'] and n not in ('operator_abort', 'feedback_latency_50ms')]; N.sort(key=lambda n: -M[n]['detection_ms']); y = np.arange(len(N)); d = np.array([M[n]['detection_ms'] for n in N]); s = np.array([max(M[n]['robot_stopped_after_detection_ms'] or 0, M[n]['last_step_after_detection_ms'] or 0) for n in N])
    f, ax = plt.subplots(1, 2, figsize=(9.6, .3 * len(N) + 1.4), sharey=True, width_ratios=[1.9, 1]); seen = s > 5
    for i in y[seen]: ax[0].plot([d[i], d[i] + s[i]], [i, i], color='#c8c8c8', lw=2.5, zorder=1)
    ax[0].plot(d, y, 'o', ms=7, color=ROB, label='défaut détecté'); ax[0].plot((d + s)[seen], y[seen], 'D', ms=6, color=EXT, label='mouvement terminé'); ax[0].set_xscale('log'); ax[0].set_xlim(6, 2e4); ax[0].set_xticks([10, 100, 1000, 10000], ['10 ms', '100 ms', '1 s', '10 s']); ax[0].set_xlabel('temps après le défaut (échelle logarithmique)'); ax[0].set_yticks(y, [tr[M[n]['scenario']] for n in N]); ax[0].legend(loc='upper right', fontsize=9)
    r = [M[n].get('residual_extrusion_mm') or 0 for n in N]; ax[1].barh(y, r, .55, color=EXT); ax[1].axvline(0, color=GR, lw=.8); [ax[1].text(max(v, 0) + .015, i, f'{v:+.3f}'.replace('.', ','), va='center', fontsize=8.5) for i, v in enumerate(r)]; ax[1].set_xlabel('filament en trop (+)\nou en moins (−) [mm]'); ax[1].margins(x=.2); comma(ax[1], 'x'); save(f, 'defauts'); print(len(N), [M[n]['scenario'] for n in N])


def preliminary():
    c = json.loads((K / 'results/xe_sync_study/2026-12-10/metrics.json').read_text())['cases']; print(list(c)); f, ax = plt.subplots(figsize=(8, 3.1))
    for n, l, q in (('baseline', 'conversion initiale', ROB), (next(x for x in c if 'comp' in x or 'short' in x or 'absorb' in x), 'après correction', VER)):
        z = c[n]['strokes']; e = [k for k in z[0] if 'err' in k and 'end' in k]; e = e[0] if e else None; print(n, list(z[0])); ax.plot([q_['t_ref_end'] for q_ in z], [q_[e] for q_ in z], '.-', color=q, label=l)
        ax.annotate(f"{fr(z[-1][e])} ms", (z[-1]['t_ref_end'], z[-1][e]), xytext=(5, 0), textcoords='offset points', va='center', fontsize=9.5)
    ax.set_xlim(0, 81); ax.set_xlabel('temps de référence [s]'); ax.set_ylabel('retard de Klipper\nsur le robot [ms]'); ax.legend(loc='upper left'); save(f, 'essai_preliminaire')


def deposits(R):
    f, ax = plt.subplots(2, 3, figsize=(9.8, 6.4), layout='constrained')
    for j, n in enumerate(('square', 'cube', 'towers')):
        g, G = geometry(R[n], K / f'benchmark/cad/{n}.stl'); real, ideal, tri, region, A, B = G; L = min(R[n].p.meta['layers'] - 1, 5); e = [real.lo[0], real.lo[0] + real.thick.shape[2] * .05, real.lo[1], real.lo[1] + real.thick.shape[1] * .05]; T = section(tri, (L + .5) * H, real.lo, real.thick.shape[1:])
        i1 = ax[0, j].imshow(real.thick[L], origin='lower', extent=e, cmap=F.SEQ, vmin=0, vmax=.45, interpolation='nearest'); ax[0, j].contour(T, levels=[.5], extent=e, colors=[EXT], linewidths=1.2); ax[0, j].set_title(f'{NOM[n]}, couche {L + 1}')
        i2 = ax[1, j].imshow(real.thick[L] - ideal.thick[L], origin='lower', extent=e, cmap=F.DIV, vmin=-.15, vmax=.15, interpolation='nearest'); ax[1, j].set_title('réalisé − prévu')
        for a in ax[:, j]: a.grid(False); a.set_xlabel('x [mm]'); a.set_aspect('equal', 'datalim' if n != 'towers' else 'box'); comma(a)
        print(n, {k: g[k] for k in ('cad_volume_mm3',)}, g['executed']['overlap'])
    ax[0, 0].set_ylabel('y [mm]'); ax[1, 0].set_ylabel('y [mm]'); f.colorbar(i1, ax=ax[0, :].tolist(), label='épaisseur [mm]', shrink=.8, pad=.015); ax[0, 2].set_anchor('C'); f.colorbar(i2, ax=ax[1, :].tolist(), label='écart [mm]', shrink=.8, pad=.015); f.savefig(O / 'depot_reconstruit.pdf', dpi=220, bbox_inches='tight'); plt.close(f); print('depot')


theorie(); start(); flow(); faults(); preliminary(); strategies()
R = {n: Run(C / 'final' / n) for n in ('square', 'cube', 'towers', 'representative')}
placement_all(R); sawtooth(R); detail(R['towers'], *interval(R['towers']), 'detail_tours'); detail(R['representative'], 2.0, 8.0, 'detail_courbes'); detail(R['cube'], *interval(R['cube']), 'detail_cube'); deposits(R)
