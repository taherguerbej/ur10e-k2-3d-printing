; Hardware-free smoke test: extrusion-only moves, fans, pressure advance. NO heating.
M83
RESPOND MSG="k2 smoke test start"
G92 E0
M106 S128
M107
G1 E5 F300
G1 E-1 F1800
G1 E1 F1800
SET_PRESSURE_ADVANCE ADVANCE=0.03 SMOOTH_TIME=0.04
G1 E10 F120
G4 P100
G1 E2.5 F60
M400
M84
