# 7. Fault injection

Part: two towers. The fault comes at 13.1 s, in the middle of a wall line at 15 mm/s, unless stated otherwise. Robot: URSim through the official driver.
Extruder: unmodified Klipper with a virtual board.

> These are **software** faults. They show what the programs do. They do not validate fuses, heaters, brakes, wiring or safety functions.

![Detection and stop](../figures/faults.png)

| Fault | Detected | Stop sent after | Robot still | Last step | Residual, mm | Largest shift, mm | Code | End state | Stop seen: robot / extruder |
|---|---|---|---|---|---|---|---|---|---|
| robot starts 50 ms late | 377 ms | 0.3 ms | 88 ms | -314 ms | +0.000 | – | `SYNC_OFFSET` | FAULT | stopped / stopped |
| robot starts 12 ms late | 375 ms | 0.3 ms | 86 ms | -312 ms | +0.000 | – | `SYNC_OFFSET` | FAULT | stopped / stopped |
| trajectory reaches the robot 3.2 s late | before motion | 0.1 ms | – | – | – | – | `START_NOT_CONFIRMED` | FAULT | stopped / stopped |
| extruder schedule 50 ms late | before motion | 0.2 ms | – | – | – | – | `EXTRUDER_SCHEDULE` | FAULT | stopped / stopped |
| extruder schedule 3 ms late | – | – | 90 ms | -53 ms | -0.012 | 0.15 | none | IDLE | stopped / stopped |
| robot speed 80 % | 31 ms | 0.3 ms | 113 ms | -1 ms | -0.001 | 0.06 | `ROBOT_SPEED_SCALING` | FAULT | stopped / stopped |
| robot speed 50 % | 31 ms | 0.3 ms | 129 ms | -0 ms | +0.001 | 0.08 | `ROBOT_SPEED_SCALING` | FAULT | stopped / stopped |
| unexpected robot pause | 10 ms | 0.2 ms | 110 ms | -2 ms | -0.005 | 0.06 | `ROBOT_SPEED_SCALING` | FAULT | stopped / stopped |
| External Control program stopped on the robot | 10 ms | 0.3 ms | 38 ms | 0 ms | -0.019 | 0.06 | `ROBOT_SPEED_SCALING` | FAULT | stopped / stopped |
| network between driver and robot cut | 81 ms | 0.2 ms | not visible | -1 ms | +0.059 | 1.18 | `SYNC_ROBOT_LATE` | FAULT | **unknown** / stopped |
| robot feedback 50 ms late from here on | – | – | – | – | – | 0.12 | none | COMPLETED | part completed |
| robot feedback 150 ms late from here on | 102 ms | 0.2 ms | 95 ms | -2 ms | -0.003 | 0.07 | `ROBOT_COMMUNICATION` | FAULT | **unknown** / stopped |
| Klipper host process frozen for 250 ms | – | – | – | – | – | 0.09 | none | COMPLETED | part completed |
| Klipper host process frozen for 3 s | 284 ms | 0.2 ms | 95 ms | 769 ms | +0.517 | 0.08 | `EXTRUDER_COMMUNICATION` | FAULT | stopped / stopped |
| Klipper host process killed | 11 ms | 0.3 ms | 95 ms | 282 ms | +0.205 | 0.07 | `EXTRUDER_GCODE` | FAULT | stopped / **unknown** |
| serial link to the K2 board lost | 2.1 s | 0.2 ms | 73 ms | -1.6 s | -0.114 | 18.96 | `EXTRUDER_BOARD_LINK` | FAULT | stopped / **unknown** |
| motor controller raises its fault line (PB12) | 51 ms | 0.2 ms | 95 ms | -2 ms | +0.001 | 0.07 | `EXTRUDER_MOTOR_FAULT` | FAULT | stopped / stopped |
| invented motor that cannot follow more than 0.5 mm/s filament | 54 ms | 0.3 ms | 85 ms | -32 ms | +0.000 | – | `EXTRUDER_MOTOR_FAULT` | FAULT | stopped / stopped |
| filament sensor opens | 142 ms | 0.2 ms | 98 ms | -0 ms | -0.001 | 0.06 | `FILAMENT_RUNOUT` | FAULT | stopped / stopped |
| heater stops working | 5.2 s | 0.3 ms | 95 ms | -1 ms | +0.002 | 0.06 | `TEMPERATURE_LOW` | FAULT | stopped / stopped |
| thermistor wire breaks | 153 ms | 0.3 ms | 96 ms | -0 ms | +0.003 | 0.07 | `TEMPERATURE_LOW` | FAULT | stopped / stopped |
| operator asks for a normal stop | – | – | 92 ms | -54 ms | -0.012 | 0.14 | none | IDLE | stopped / stopped |
| operator abort button (software) | 0 ms | 0.3 ms | 97 ms | -1 ms | +0.003 | 0.07 | `OPERATOR` | FAULT | stopped / stopped |
| no fault for 18 s, then a normal stop | – | – | 90 ms | -52 ms | -0.012 | 0.13 | none | IDLE | stopped / stopped |

How to read it: *Detected* counts from the fault. *Robot still* and *last step* count from the detection. *Residual* is filament beyond the
point where the arm stopped (negative: too little filament came out). *Largest shift* is the largest placement error until the stop. *Stop seen* is what fresh feedback proved
after the request; `unknown` means that the machine could not be seen, not that it went on. Every scenario ended with its expected outcome (`EXPECT` in `tests/run_fault_injection.py`).
One expectation was corrected after the run: with robot data 150 ms old, the arm's stop cannot count as seen. The supervisor was right and the table was wrong; the scenario was repeated.

## Remarks

- **No fault was missed, and no faultless run was stopped.** A 3 ms offset and a 250 ms freeze are inside the limits, so the print goes on, as intended.
- **"Stop seen" is not the same as "stop sent".** Every fault stopped both machines in the recordings. The last column says what the *supervisor* could see at that moment.
  In four scenarios one machine cannot be seen: network cut, robot data 150 ms old, Klipper killed, board link cut. The supervisor then reports `stop not confirmed`.
  The version of the morning had one flag for both machines, and it said `confirmed` in all four.
- **Start faults are caught early.** A late trajectory or a wrong Klipper schedule ends the run *before* anything moves. A trajectory that reaches the controller only after the abort is cancelled
  on arrival: the arm moved 0.0 mm. A robot that starts late is seen after 0.4 s.
- **Serial link to the K2 board lost: the weakest case.** Klipper renews its link statistics once per second, so the loss is noticed after 1 to 2.3 s,
  depending on the moment of the cut: 1.2 s in two runs and 2.2 s in two others. The extruder runs dry after 0.6 s and the arm moves on without filament: 19 mm in this run
  (15 mm/s, from 0.6 s to about 2.2 s, minus the corner). Without our extra check Klipper itself needs about 5 s. Document 10 lists a faster method; the protocol (stage 11c) asks whether the cell accepts this travel.
- **Heater failure** is seen after about 5 s, when the temperature has fallen by 10 °C. PLA still flows at that point.
- **Broken thermistor wire:** Klipper's average falls through our low limit within 0.2 s. Klipper's own check follows.
- **Dead or frozen Klipper:** the stop command cannot be processed; the board finishes what it already has. The amount depends on the moment: 0.2 to 0.5 mm of filament over several runs.
- **Network to the robot cut:** noticed because the last known position falls behind the plan. The arm's real stop is not visible to us. UR's program stops the arm by itself when set-points stay away; check it at stage 11c.
- **50 ms feedback delay** is tolerated: the whole part was completed, as in the morning. The first version of the supervisor stopped such a run after 40 s, when a short pause of its own came on top.
- **Motor saturation** uses an invented motor (follows at most 0.5 mm/s of filament, then raises PB12). It tests the reaction only. Whether the real motor
  reports saturation on PB12 is unknown (B3).
- **Recovery** was tried after seven of the faults, and the supervisor returned to IDLE every time. With PB12 active, the robot program stopped or the robot network cut, `reset` was refused until the cause was removed.
  After a speed reduction `reset` is accepted at once, but the next start waits for 100 % speed. After the dashboard's `pause` it is refused until the controller answers again (30 s in this test).
- **Retreat:** as soon as a healthy arm was seen at rest, it lifts the nozzle by 10 mm, so that it does not melt into the part. This is a separate movement with its own record.

## Modelled stop and real Klipper

The earlier model in the functional validation assumed that Klipper discards its queue at once on an emergency stop, and continues for about 1 s when the
G-code stream simply ends. The runs here use the real Klipper program and confirm both: after an abort the last step comes within 2 ms; when Klipper dies, its board continues for 292 ms; when only the G-code stream ends, for 1.0 s.

## Stop before the print starts

All cases through the operator's ROS services, with the node, URSim and unmodified Klipper (`tests/run_node_test.py`).

| Operator action (ROS service) | Arm at rest after | Heater target in Klipper | Reported after | Ends in |
|---|---|---|---|---|
| stop while the path is checked | did not move | 0 → 0 °C, still 0 after 5 s | 1.65 s | IDLE |
| stop during the approach | 0.20 s | 210 → 0 °C, still 0 after 5 s | 0.33 s | IDLE |
| abort during the approach | 0.20 s | 210 → 0 °C, still 0 after 5 s | 0.32 s | FAULT |
| stop while waiting for the start | did not move | 210 → 0 °C, still 0 after 5 s | 0.33 s | IDLE |
| abort while waiting for the start | did not move | 210 → 0 °C, still 0 after 5 s | 0.33 s | FAULT |

An aborted start does not authorise the next one: after an abort while ARMED, the next run on the same node needed its own confirmation, and printed. A path 5 mm below the bed and a MoveIt that refuses the
print bed were both refused with a reason, without motion and with the heater target at zero. The morning's version accepted that path and heated the nozzle.

## If the supervisor itself dies

The robot controller owns the whole trajectory, so this case needs its own protection. Test: the process is killed in mid-print or during the approach (`tests/run_node_test.py`).

| | Arm | Extruder | Heater |
|---|---|---|---|
| Without watchdog | **still moving after 6 s** | runs dry after 1.0 s | **stays on** |
| With watchdog | still after 0.38 s | last step after 0.28 s | off |
| With watchdog, during the approach | still after 1.18 s | no motion yet | off |

**The watchdog must always run.** It does not help if the whole PC stops. Then the robot program stops by itself when no set-points arrive, and the board's
firmware switches the heater off after a few seconds. Neither has been tested on hardware.
