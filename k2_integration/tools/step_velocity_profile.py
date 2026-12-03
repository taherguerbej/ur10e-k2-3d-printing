#!/usr/bin/env python3
"""Rebuild extruder step times from a decoded Klipper stream (parsedump output) and compare
the resulting filament velocity with the ideal E_dot(s) = dE/ds * v_tcp(s).

Usage: python3 -I step_velocity_profile.py profile.json steps_per_mm OUTPNG A.txt B.txt
Step time model (Klipper queue_step): for each of `count` steps: t += interval; interval += add.
Clock: 120 MHz (CLOCK_FREQ of the nozzle firmware dictionary).
"""
import json, re, sys
import numpy as np
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
CLK = 120e6
prof = json.load(open(sys.argv[1])); spm = float(sys.argv[2]); png = sys.argv[3]; files = sys.argv[4:]

def step_times(path):
    t, out, ivs = 0, [], []
    for m in re.finditer(r'queue_step oid=0 interval=(\d+) count=(\d+) add=(-?\d+)', open(path).read()):
        iv, n, add = int(m.group(1)), int(m.group(2)), int(m.group(3))
        for _ in range(n):
            t += iv; out.append(t); ivs.append(iv); iv += add
    return np.array(out, dtype=float) / CLK, np.array(ivs, dtype=float) / CLK

def analyse(path):
    ts, ivs = step_times(path)
    # junction metric: per-step velocity (single step) around each interior segment boundary,
    # divided by the ideal velocity of the slower adjacent segment. ~1 = no slowdown.
    nseg = len(prof["v_tcp_mm_s"]); seg_steps = prof["dE_ds"] * prof["segment_mm"] * spm
    vstep = (1 / spm) / ivs
    jr = []
    for j in range(1, nseg):
        x = int(round(j * seg_steps))
        vmin = vstep[max(0, x - 5):x + 5].min()
        vref = prof["dE_ds"] * min(prof["v_tcp_mm_s"][j - 1], prof["v_tcp_mm_s"][j])
        jr.append(vmin / vref)
    e = np.arange(1, len(ts) + 1) / spm                 # filament position (mm)
    # velocity over windows of 20 steps (~0.04 mm)
    k = 4
    tv = ts[k:]; vv = (k / spm) / np.maximum(ts[k:] - ts[:-k], 1e-9)
    # ideal: E_dot at the filament position e (piecewise constant along the path)
    seg_e = prof["dE_ds"] * prof["segment_mm"]
    idx = np.minimum((e[k:] / seg_e).astype(int), len(prof["v_tcp_mm_s"]) - 1)
    vid = prof["dE_ds"] * np.array(prof["v_tcp_mm_s"])[idx]
    duration = ts[-1] - ts[0]
    ideal_duration = sum(prof["segment_mm"] / v for v in prof["v_tcp_mm_s"])
    return dict(file=path, steps=len(ts), e_mm=float(e[-1]), duration_s=float(duration),
                ideal_duration_s=ideal_duration, junction_min_over_ideal=[round(x, 3) for x in jr],
                junctions_below_90pct=int(sum(x < 0.9 for x in jr)),
                median_abs_err_pct=float(np.median(np.abs(vv - vid) / vid) * 100)), (tv, vv, vid)

res, fig = [], plt.figure(figsize=(9, 5))
for f, lab in zip(files, ["A: extrude-only G1 E", "B: virtual axis G1 X(s) E"]):
    r, (tv, vv, vid) = analyse(f); r["case"] = lab; res.append(r)
    plt.plot(tv - tv[0], vv, label="%s (junctions < 90 %% of ideal: %d/%d)" % (lab, r["junctions_below_90pct"], len(r["junction_min_over_ideal"])))
plt.plot(tv - tv[0], vid, "k--", lw=1, label="ideal dE/ds x v_TCP (case B time base)")
plt.xlabel("time (s)"); plt.ylabel("filament velocity (mm/s)")
plt.title("Klipper-planned extruder velocity, decoded from the MCU command stream (no hardware)")
plt.legend(fontsize=8); plt.grid(alpha=.3); plt.tight_layout(); plt.savefig(png, dpi=120)
print(json.dumps(res, indent=1))
