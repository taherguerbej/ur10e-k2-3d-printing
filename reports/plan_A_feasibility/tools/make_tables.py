#!/usr/bin/env python3
"""Tableau des 24 scénarios de défaut, écrit depuis faults_ursim.json.   make_tables.py CAMPAGNE SORTIE.tex"""
import json, sys                                                      # noqa: E401
from pathlib import Path
M = json.loads((Path(sys.argv[1]) / 'faults/faults_ursim.json').read_text())
T = dict(robot_start_50ms='robot parti 50 ms trop tard', robot_start_12ms='robot parti 12 ms trop tard', robot_start_message_late='trajectoire reçue 3,2 s trop tard', extruder_start_50ms='calendrier de l’extrudeur décalé de 50 ms', extruder_start_3ms='calendrier de l’extrudeur décalé de 3 ms', speed_80='vitesse du robot à 80 \\%', speed_50='vitesse du robot à 50 \\%',
         pause='pause inattendue du robot', robot_program_stopped='programme External Control arrêté', robot_link_lost='réseau du robot coupé', feedback_latency_50ms='retour du robot retardé de 50 ms', feedback_latency_150ms='retour du robot retardé de 150 ms', host_freeze_250ms='Klipper figé 250 ms', host_freeze_3s='Klipper figé 3 s', klipper_killed='Klipper tué', board_link_lost='liaison série de la carte perdue',
         motor_fault_line='défaut du moteur (PB12)', motor_saturation='moteur fictif limité à 0,5 mm/s', filament_runout='fin de filament', heater_failure='chauffe en panne', thermistor_open='fil de thermistance coupé', operator_stop='arrêt normal demandé', operator_abort='arrêt immédiat demandé', nominal='aucun défaut, puis arrêt normal')
ms = lambda x: '--' if x is None else (f'\\num{{{x:.0f}}} ms' if abs(x) < 1000 else f'\\num{{{x / 1000:.1f}}} s')      # noqa: E731
S = dict(stopped='vu', unknown='\\textbf{inconnu}'); R = []
for n, t in T.items():
    m = M[n]; ev = m['evidence']; d = m.get('detection_ms'); free = m.get('code') is None; vis = ev.get('robot', {}).get('outcome') != 'unknown' or n == 'feedback_latency_150ms'
    det = 'toléré' if free and n not in ('operator_stop', 'nominal') else '--' if free else 'avant départ' if d < 0 else ms(d); r, s, e = (m.get(k) for k in ('robot_stopped_after_detection_ms', 'last_step_after_detection_ms', 'residual_extrusion_mm'))
    R.append(' & '.join([t, det, ms(r) if vis else 'non visible', ms(s), '--' if e is None else f'\\num{{{e:+.3f}}}', '--' if m.get('code') is None else '\\code{' + m.get('code') + '}', m['state'], ' / '.join(S[ev[k]['outcome']] for k in ('robot', 'extruder')) if ev else 'pièce finie']) + '\\\\')
H = 'Défaut & Détection & Robot immobile & Dernier pas & Résidu [mm] & Code & État & Arrêt vu : robot / extr.\\\\\\midrule'
Path(sys.argv[2]).write_text('\\begin{longtable}{@{}L{4.7cm}L{1.4cm}L{1.6cm}L{1.3cm}rL{4.4cm}L{2.2cm}L{2.2cm}@{}}\n\\caption[Les 24 scénarios de défaut]{Les 24 scénarios de défaut sur URSim et Klipper. La détection est comptée depuis le défaut ; l’arrêt du robot et le dernier pas sont comptés depuis la détection (valeur négative : avant). Le résidu est le filament en trop ($+$) ou en moins ($-$).}\\label{tab-defauts}\\\\\\toprule\n' + H + '\\endfirsthead\\toprule\n' + H + '\\endhead\\bottomrule\\endfoot\n' + '\n'.join(R).replace('’', "'") + '\n\\end{longtable}\n'); assert len(R) == len(M) == 24; print(len(R))
