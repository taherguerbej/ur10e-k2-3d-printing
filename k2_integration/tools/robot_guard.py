"""PROTOTYPE: decides from RTDE-style samples whether the robot still follows the shared time law. Offline tested only.

Inputs per 500 Hz sample: names of the RTDE output recipe of ur_robot_driver (rtde_output_recipe.txt).
Policy: no attempt to slow the extruder down (see report, Q7); any deviation ends the run on both sides."""
import numpy as np


class Guard:
    def __init__(self, plan_t, plan_xyz, scaling_min=0.995, lag_max=0.050, nominal_lag=0.0, stale=0.010, count=2, tol_mm=0.05):
        self.t, self.x = np.asarray(plan_t), np.asarray(plan_xyz); self.p = dict(sm=scaling_min, lag=lag_max, nl=nominal_lag, stale=stale, n=count, tol=tol_mm)
        self.last = None; self.bad = 0

    def poll(self, t):
        """Call at a fixed rate even without data: silence is a fault."""
        return 'stale robot data' if self.last is not None and t - self.last > self.p['stale'] else None

    def update(self, t, speed_scaling, target_speed_fraction, runtime_state, safety_mode, tcp_mm):
        r = self.poll(t); self.last = t
        if r: return r
        if safety_mode not in (1, 2): return f'safety mode {safety_mode}'                      # 1 normal, 2 reduced
        if runtime_state != 2: return f'robot program not running ({runtime_state})'           # 2 playing
        why = None
        if speed_scaling * target_speed_fraction < self.p['sm']: why = f'speed scaling {speed_scaling * target_speed_fraction:.2f}'
        else:
            # the tool must be near some plan point of the last or next lag_max seconds (a nearest-point search is ambiguous on a wipe)
            a = t - self.p['nl']; q = np.linspace(a - self.p['lag'], a + self.p['lag'], 41); w = np.stack([np.interp(q, self.t, self.x[:, j]) for j in range(3)], 1)
            d = np.linalg.norm(w - tcp_mm, axis=1).min()
            if d > self.p['tol']: why = f"more than {1e3 * self.p['lag']:.0f} ms away from the plan ({d:.2f} mm)"
        self.bad = self.bad + 1 if why else 0
        return why if self.bad >= self.p['n'] else None
