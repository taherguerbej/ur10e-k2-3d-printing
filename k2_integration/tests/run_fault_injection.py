#!/usr/bin/env python3
"""Software fault injection on the integrated system: supervisor + UR driver (URSim or mock) + unmodified Klipper + virtual K2 board.

  run_fault_injection.py KLIPPER_DIR KLIPPY_PYTHON OUT_DIR [--hardware ursim|mock] [--only NAME ...]
The part is the two-tower benchmark. Faults are injected at plan time 13.1 s (inside a 9.6 mm wall line at 15 mm/s). Times are seconds after the planned start.
Every scenario has an expected outcome (EXPECT), also for what may be claimed about the stop of each machine. Exit code 1: at least one differs.
A software test: it shows what the programs do. It does not show that a real motor, heater or brake behaves this way."""
import argparse, json, os, signal, subprocess, sys, threading, time                                   # noqa: E401
from pathlib import Path
import numpy as np
K2 = Path(__file__).resolve().parents[1]; sys.path[:0] = [str(K2 / 'tests'), str(K2 / 'benchmark')]
from rig import KlipperBench, KlipperExtruder, Limits, Ros, SPM, execute, now                         # noqa: E402
from k2_execution.plan import make                                                                    # noqa: E402

T = 13.1
PORTS = '29999,30001,30002,30003,30004,50001,50002,50003,50004'

OK = ('stopped', 'stopped')                                          # robot, extruder: seen in fresh feedback after the request
EXPECT = {                                                           # scenario -> final state, allowed fault codes, evidence of the stop
    'nominal': ('IDLE', None, OK), 'operator_stop': ('IDLE', None, OK), 'extruder_start_3ms': ('IDLE', None, OK), 'feedback_latency_50ms': ('COMPLETED', None, None), 'host_freeze_250ms': ('COMPLETED', None, None),
    'robot_start_50ms': ('FAULT', 'SYNC_OFFSET', OK), 'robot_start_12ms': ('FAULT', 'SYNC_OFFSET', OK), 'robot_start_message_late': ('FAULT', 'START_NOT_CONFIRMED', OK), 'extruder_start_50ms': ('FAULT', 'EXTRUDER_SCHEDULE', OK),
    'speed_80': ('FAULT', 'ROBOT_SPEED_SCALING', OK), 'speed_50': ('FAULT', 'ROBOT_SPEED_SCALING', OK), 'pause': ('FAULT', 'ROBOT_SPEED_SCALING', OK), 'feedback_latency_150ms': ('FAULT', 'ROBOT_COMMUNICATION', ('unknown', 'stopped')),      # the data stay 150 ms old; only data younger than 100 ms are evidence
    'host_freeze_3s': ('FAULT', 'EXTRUDER_COMMUNICATION', OK), 'klipper_killed': ('FAULT', 'EXTRUDER_GCODE EXTRUDER_COMMUNICATION', ('stopped', 'unknown')), 'board_link_lost': ('FAULT', 'EXTRUDER_BOARD_LINK', ('stopped', 'unknown')),
    'motor_fault_line': ('FAULT', 'EXTRUDER_MOTOR_FAULT', OK), 'motor_saturation': ('FAULT', 'EXTRUDER_MOTOR_FAULT', OK), 'filament_runout': ('FAULT', 'FILAMENT_RUNOUT', OK), 'heater_failure': ('FAULT', 'TEMPERATURE_LOW', OK), 'thermistor_open': ('FAULT', 'TEMPERATURE_LOW EXTRUDER_SHUTDOWN', OK),
    'operator_abort': ('FAULT', 'OPERATOR', OK), 'robot_program_stopped': ('FAULT', 'ROBOT_SPEED_SCALING ROBOT_PROGRAM_STOPPED ROBOT_TRAJECTORY', OK), 'robot_link_lost': ('FAULT', 'SYNC_ROBOT_LATE ROBOT_COMMUNICATION ROBOT_PROGRAM_STOPPED', ('unknown', 'stopped'))}


def verdict(n, M):
    """'' or what differs from EXPECT."""
    s, codes, ev = EXPECT[n]; w = []
    if M['state'] != s: w.append(f"state {M['state']}, expected {s}")
    if (M['code'] or '') not in ((codes or '').split() or ['']): w.append(f"code {M['code']}, expected {codes}")
    e = tuple(M['evidence'].get(m, {}).get('outcome') for m in ('robot', 'extruder')) if M['evidence'] else None
    if ev != e: w.append(f'stop evidence {e}, expected {ev}')
    if M.get('state_after_reset', 'IDLE') != 'IDLE': w.append(f"after the repair: {M['state_after_reset']} {M.get('reset_after_repair')}")
    if n == 'robot_start_message_late' and not (M['late_goal_cancelled'] and M['arm_moved_mm'] < .05): w.append(f"the late goal: cancelled {M['late_goal_cancelled']}, arm moved {M['arm_moved_mm']:.3f} mm")
    return '; '.join(w)


class LateClient:
    """The action client of the robot adapter, with a network that delivers the goal `d` seconds late. The adapter has already sent it and waits for the answer."""
    def __init__(self, act, d): self.act, self.d, self.handle = act, d, None
    def __getattr__(self, n): return getattr(self.act, n)
    def send_goal_async(self, g):
        from rclpy.task import Future
        out = Future()

        def answered(f): self.handle = f.result(); out.set_result(self.handle)
        threading.Timer(self.d, lambda: self.act.send_goal_async(g).add_done_callback(answered)).start(); return out


def cut_robot(on):
    """Drop every packet between the driver and the robot controller (only possible inside the private network namespace)."""
    for side in ('--sports', '--dports'): subprocess.run(['iptables', '-A' if on else '-D', 'INPUT', '-p', 'tcp', '-m', 'multiport', side, PORTS, '-j', 'DROP'], check=True)


def later(s, f):
    def run():
        try: f()
        except OSError: pass                                         # the run ended first and the bench is closed
    threading.Timer(s, run).start()


def scenarios(ros, b, ext):
    """name -> (description, hooks, patches(robot/extruder start), bench options)"""
    r, u = ros.robot, ros.hardware == 'ursim'; inj = lambda f: [(T, lambda s: f())]                  # noqa: E731
    S = {'nominal': ('no fault', [], {}), 'robot_start_50ms': ('robot starts 50 ms late', [], dict(robot=.05)), 'robot_start_12ms': ('robot starts 12 ms late', [], dict(robot=.012)), 'robot_start_message_late': ('trajectory reaches the robot 3.2 s late', [], dict(robot_send=3.2)),
         'extruder_start_50ms': ('extruder schedule 50 ms late', [], dict(extruder=.05)), 'extruder_start_3ms': ('extruder schedule 3 ms late', [], dict(extruder=.003)),
         'speed_80': ('robot speed 80 %', inj(lambda: ros.speed(.8)), {}), 'speed_50': ('robot speed 50 %', inj(lambda: ros.speed(.5)), {}),
         'pause': ('unexpected robot pause', inj(lambda: ros.trigger('/dashboard_client/pause') if u else ros.speed(0.0)), {}),
         'feedback_latency_50ms': ('robot feedback 50 ms late from here on', inj(lambda: setattr(r, 'latency', .05)), {}), 'feedback_latency_150ms': ('robot feedback 150 ms late from here on', inj(lambda: setattr(r, 'latency', .15)), {}),
         'host_freeze_250ms': ('Klipper host process frozen for 250 ms', inj(lambda: (b.do('pause_klippy'), later(.25, lambda: b.do('resume_klippy')))), {}), 'host_freeze_3s': ('Klipper host process frozen for 3 s', inj(lambda: (b.do('pause_klippy'), later(3.0, lambda: b.do('resume_klippy')))), {}),
         'klipper_killed': ('Klipper host process killed', inj(lambda: b.do('kill_klippy')), {}), 'board_link_lost': ('serial link to the K2 board lost', inj(lambda: b.do('board_off')), {}),
         'motor_fault_line': ('motor controller raises its fault line (PB12)', inj(lambda: b.do('press', 0b10)), {}), 'motor_saturation': ('invented motor that cannot follow more than 0.5 mm/s filament', [], dict(motor=0.5)),
         'filament_runout': ('filament sensor opens', inj(lambda: b.do('press', 0b01)), {}), 'heater_failure': ('heater stops working', [(6.0, lambda s: b.do('heater_works', False))], {}), 'thermistor_open': ('thermistor wire breaks', inj(lambda: b.do('sensor', 'open')), {}),
         'operator_stop': ('operator asks for a normal stop', [(T, lambda s: s.stop())], {}), 'operator_abort': ('operator abort button (software)', [(T, lambda s: s.abort())], {})}
    if u: S.update(robot_program_stopped=('External Control program stopped on the robot', inj(lambda: ros.trigger('/dashboard_client/stop')), {}), robot_link_lost=('network between driver and robot cut', inj(lambda: cut_robot(True)), {}))
    return S


def measure(name, what, plan, R, t_inj, lim):
    """All numbers come from the recorded joint states and step pulses."""
    from analysis import chain
    ev = {k: [e for e in R['events'] if e[1] == k] for k in {e[1] for e in R['events']}}; f = R['fault']; M = dict(scenario=what, state=R['state'], code=f['code'] if f else None, text=f['text'] if f else None, injected_s=t_inj)
    td = ev['fault'][0][0] if 'fault' in ev else ev['controlled stop'][0][0] if 'controlled stop' in ev else None; sent = ev.get('abort sent')
    st, sg = R['st'], R['sg']; e = np.cumsum(sg) / SPM if len(sg) else np.zeros(0); fil = lambda t: np.interp(t, st, e, left=0, right=e[-1] if len(e) else 0) if len(e) else np.zeros_like(np.asarray(t, float))     # noqa: E731
    if len(R['rt']):
        x = chain().tcp_mm(R['rq']); S = R['samples']; ok = len(S) > 0
        if ok: w = (S[:, 0] > 0.3); rate = np.interp(S[:, 2], plan.t, np.gradient(plan.e, plan.s + 1e-12 * np.arange(len(plan.s)))); dep = w & (rate > .02) & (rate < .1); M['largest_position_lag_mm'] = float(np.abs(S[w, 3]).max()) if w.any() else 0.0
        if ok and dep.any(): M['largest_placement_error_mm'] = float(np.abs((fil(S[dep, 0]) - np.interp(S[dep, 2], plan.t, plan.e)) / rate[dep]).max())
    if td is not None:
        M['detected_s'] = td; M['detection_ms'] = 1e3 * (td - t_inj) if t_inj is not None else None
        if sent: M['request_to_extruder_ms'] = 1e3 * sent[0][3]['extruder_s']; M['request_to_robot_ms'] = 1e3 * sent[0][3]['robot_s']; M['request_s'] = sent[0][0] - sent[0][3]['robot_s'] - sent[0][3]['extruder_s']
        if td > 0 and len(R['rt']):
            v = np.r_[0, np.linalg.norm(np.diff(x, axis=0), axis=1)] / np.r_[1, np.maximum(np.diff(R['rt']), 1e-4)]; lift = ev['retreat'][0][0] if 'retreat' in ev else 1e9; k = np.flatnonzero((v > 1.0) & (R['rt'] < lift) & (R['rt'] > 0)); t_stop = R['rt'][k[-1]] if len(k) else td
            last = st[st < (lift if sent is None else 1e9)]; t_last = float(last[-1]) if len(last) else None; M['robot_stopped_after_detection_ms'] = 1e3 * (t_stop - td); M['last_step_after_detection_ms'] = 1e3 * (t_last - td) if t_last else None
            i = (R['rt'] >= td) & (R['rt'] <= t_stop + .002); M['robot_path_after_detection_mm'] = float(np.linalg.norm(np.diff(x[i], axis=0), axis=1).sum()) if i.sum() > 1 else 0.0
            M['filament_after_detection_mm'] = float(fil(1e9) - fil(td)); M['filament_after_request_mm'] = float(fil(1e9) - fil(M.get('request_s', td)))
            # where did the tool stop on the plan, and how much filament does the plan give up to that place?
            j = np.argmin(np.abs(R['rt'] - min(t_stop + .05, R['rt'][-1]))); c = np.interp(R['rt'][j], R['samples'][:, 0], R['samples'][:, 2]) if len(R['samples']) else td; n = np.flatnonzero(np.abs(plan.t - c) < .4); m = n[np.argmin(np.linalg.norm(plan.xyz[n] - x[j], axis=1))]
            M['stop_plan_time_s'] = float(plan.t[m]); M['residual_extrusion_mm'] = float(fil(1e9) - plan.e[m]); M['residual_volume_mm3'] = M['residual_extrusion_mm'] * np.pi / 4 * 1.75 ** 2
    M['board_stop'] = R['board_stop']; M['events'] = R['events']; return M


if __name__ == '__main__':
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); ap.add_argument('klipper', type=Path); ap.add_argument('python', type=Path); ap.add_argument('out', type=Path); ap.add_argument('--hardware', default='ursim'); ap.add_argument('--only', nargs='*')
    a = ap.parse_args(); a.out.mkdir(parents=True, exist_ok=True); ros = Ros(a.hardware); u = a.hardware == 'ursim'; plan = make((K2 / 'benchmark/gcode/towers.gcode').read_text(), 'towers', chain=ros.robot.chain); real = ros.robot.start
    f = a.out / f'faults_{a.hardware}.json'; res = json.loads(f.read_text()) if f.exists() else {}; lim = Limits(robot_lag=0.0336 if u else 0.002); names = a.only or list(scenarios(ros, None, None))
    for n in names:
        patch = scenarios(ros, None, None)[n][2]
        with KlipperBench(a.klipper.absolute(), a.python.absolute(), temp=209.0, motor_limit=patch.get('motor'), ppm=30.0) as b:
            ext = KlipperExtruder(b.sock); what, hooks, _ = scenarios(ros, b, ext)[n]; stop = None; inject = bool(hooks)     # the scenario's own fault hooks; a normal stop may be added below
            if n == 'nominal': hooks = [(T + 5, lambda s: s.stop())]; what = 'no fault for 18 s, then a normal stop'
            if d := patch.get('robot'): ros.robot.start = lambda p, t0, d=d: real(p, t0 + d)
            act = ros.robot.act
            if d := patch.get('robot_send'): ros.robot.act = LateClient(act, d)
            if d := patch.get('extruder'):
                s0 = ext.start

                def start(p, lead, d=d): t0 = s0(p, lead + d); ext.pt0 -= d; ext.t0 -= d; return ext.t0
                ext.start = start
            if patch and 'motor' not in patch: hooks = hooks + [(T + 5, lambda s: s.stop())]
            sup, R = execute(ros, b, plan, lim, hooks, ext=ext, verbose=False)
            if inject and not R['fired']: raise SystemExit(f"{n}: the run ended before the fault was injected: {R['fault']}")
            t_inj = R['fired'][0][0] if hooks and not patch and n != 'nominal' else (0.0 if patch else None)
            if 'motor' in patch: z = b.do('motor')['trip']; t_inj = z - R['t0'] if z else None
            M = measure(n, what, plan, R, t_inj, lim); M['evidence'] = sup.evidence
            if n == 'robot_start_message_late':
                g = ros.robot.act.handle; M['late_goal_cancelled'] = bool(g and g.accepted and ros.robot.status().goal == 'canceled'); from analysis import chain; p = chain().tcp_mm(R['rq'][R['rt'] > -1.5]); M['arm_moved_mm'] = float(np.linalg.norm(p - p[0], axis=1).max())
            ros.robot.act = act; ros.robot.start = real; ros.robot.latency = 0.0; ros.robot.delay = []
            # explicit recovery: first try without help, then after the operator has removed the cause
            if sup.state.value == 'FAULT' and n in ('operator_abort', 'speed_80', 'speed_50', 'motor_fault_line', 'pause', 'robot_program_stopped', 'robot_link_lost'):
                alive = KlipperExtruder(b.sock); sup.ext = alive; time.sleep(.5); M['reset_without_repair'] = sup.reset() if n != 'operator_abort' else None
            if n == 'robot_link_lost': cut_robot(False); time.sleep(2)
            if n in ('speed_80', 'speed_50', 'pause'): ros.speed(1.0)
            if u and n in ('pause', 'robot_program_stopped', 'robot_link_lost'): M['program_restarts'] = ros.restart_program()
            if n == 'motor_fault_line': b.do('press', 0b00); time.sleep(.2)
            if 'reset_without_repair' in M:
                time.sleep(.3)
                if u and n == 'pause':      # in headless mode the dashboard's pause stops the program; the driver's pause service then waits about 20 s for PAUSED and the dashboard answers nothing else
                    while ros.robot._silent() and now() - R['t0'] - M['detected_s'] < 60: time.sleep(.5)
                    M['robot_controller_answers_after_s'] = now() - R['t0'] - M['detected_s']
                M['reset_after_repair'] = sup.reset() if sup.state.value == 'FAULT' else 'already reset'; M['state_after_reset'] = sup.state.value; sup.ext.close()
        M['not_as_expected'] = verdict(n, M); res[n] = M; f.write_text(json.dumps(res, indent=1, default=str) + '\n'); g = lambda k, d=0: '-' if M.get(k) is None else f'{M[k]:.{d}f}'      # noqa: E731
        print(f"{n:26} {M['state']:9} {str(M['code']):24} detect {g('detection_ms')} ms, robot +{g('robot_stopped_after_detection_ms')} ms, last step +{g('last_step_after_detection_ms')} ms, residual {g('residual_extrusion_mm', 3)} mm, lag {g('largest_position_lag_mm', 2)} mm, placement {g('largest_placement_error_mm', 2)} mm", M.get('state_after_reset', ''), M.get('reset_without_repair', ''), '| stop seen:', *[f"{k} {v['outcome']}" for k, v in sup.evidence.items()], '| NOT AS EXPECTED: ' + M['not_as_expected'] if M['not_as_expected'] else '| as expected', flush=True)
        np.savez_compressed(a.out / f'{a.hardware}_{n}.npz', rt=R['rt'], rq=R['rq'], st=R['st'], sg=R['sg'], scaling=R['scaling'], samples=R['samples'], polls=R['polls'])
    ros.close()
    bad = [n for n in names if res[n]['not_as_expected']]; print('not as expected:', bad or 'none', flush=True); sys.exit(bool(bad))
