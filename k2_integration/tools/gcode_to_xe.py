#!/usr/bin/env python3
"""Moved: the G-code reader and planner is now part of the ROS 2 package k2_execution (gcode_plan.py). Kept so that earlier tests still run."""
import runpy, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / 'src/k2_execution'))
from k2_execution.gcode_plan import *                                 # noqa: E402,F401,F403
from k2_execution import gcode_plan as _g                             # noqa: E402
LEAD_S = _g.LEAD_S
if __name__ == '__main__': runpy.run_module('k2_execution.gcode_plan', run_name='__main__')
