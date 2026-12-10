"""Convert planned TCP samples to an offline, time-annotated Klipper X/E program."""
import argparse
import hashlib
from pathlib import Path

import numpy as np

from .experiment import PRINT, RATIO

MODES = {*PRINT, "travel", "lift", "lower", "stop"}


def convert(time_s, xyz_mm, mode, ratio=RATIO):
    """Use the mode at the right endpoint of each interval, as in Phase 2."""
    t = np.asarray(time_s, dtype=float)
    xyz = np.asarray(xyz_mm, dtype=float)
    modes = np.asarray(mode)
    if t.ndim != 1 or len(t) < 2 or xyz.shape != (len(t), 3) or modes.shape != t.shape:
        raise ValueError("expected N timestamps, N xyz triples and N modes, N >= 2")
    if (not np.isfinite(t).all() or not np.isfinite(xyz).all() or t[0] != 0
            or not np.all(np.diff(t) > 0) or not np.isfinite(ratio) or ratio <= 0):
        raise ValueError("invalid timestamps, positions or filament ratio")
    if not set(modes).issubset(MODES):
        raise ValueError("unrecognized trajectory mode")

    lines = ["; Virtual X only: kinematics=none. Times are reference targets in seconds.",
             "G21", "G90", "M83", "G92 X0 E0"]
    x = e = 0.0
    for i, (ds, dt) in enumerate(zip(np.linalg.norm(np.diff(xyz, axis=0), axis=1),
                                     np.diff(t)), start=1):
        segment = modes[i]
        if segment == "stop" and ds > 1e-9:
            raise ValueError(f"stop interval {i} contains TCP motion")
        if ds <= 1e-9:
            command = f"G4 P{1000 * dt:.9f}"
        else:
            x += ds
            # Difference rounded cumulative targets so relative-E rounding cannot accumulate.
            next_e = e + (ds * ratio if segment in PRINT else 0.0)
            de = round(next_e, 9) - round(e, 9)
            command = f"G1 X{x:.9f} E{de:.9f} F{60 * ds / dt:.9f}"
            e = next_e
        lines.append(f"{command} ; i={i} t_end_s={t[i]:.9f} {segment}")
    return "\n".join([*lines, "M400", ""])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trajectory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--ratio", type=float, default=RATIO, help="mm filament / mm TCP")
    args = parser.parse_args()
    if args.output.resolve() == args.trajectory.resolve():
        parser.error("output must differ from the input archive")
    with np.load(args.trajectory, allow_pickle=False) as plan:
        program = convert(plan["time_s"], plan["plan_xyz_mm"], plan["mode"], args.ratio)
    digest = hashlib.sha256(args.trajectory.read_bytes()).hexdigest()
    args.output.write_text(f"; plan_sha256={digest} dE_ds={args.ratio:.12g}\n" + program)


if __name__ == "__main__":
    main()
