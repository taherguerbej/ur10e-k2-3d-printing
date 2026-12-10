; Representative slicer-style program for the functional validation (hand-written, PrusaSlicer/Klipper conventions)
; 0.40 mm nozzle, bead 0.45 x 0.20 mm, filament 1.75 mm: E = 0.0374182 mm per mm of path at 100 % flow
; bed coordinates, centre = (110, 110)
M104 S210
M109 S210
G21
G90
M82 ; absolute extrusion
G92 E0
M107
G0 X98 Y98 Z5 F3000
G0 Z0.2 F600
G1 E2.00000 F300 ; initial prime
G92 E0
;TYPE:Perimeter - three feed rates on collinear segments, then a corner
G1 X106 Y98 E0.29935 F1200
G1 X114 Y98 E0.59869 F2400
G1 X122 Y98 E0.89804 F600
G1 X122 Y110 E1.34706 F1500
;TYPE:Flow change - 100 %, 130 %, 80 % at constant speed
G1 X114 Y110 E1.64641 F1500
G1 X106 Y110 E2.03556
G1 X98 Y110 E2.27504
G92 E0 ; position reset in the middle of a print
M106 S127
;TYPE:Arc of 10 chords, radius 8
G1 X98.0985 Y111.2515 E0.04697 F1200
G1 X98.3916 Y112.4721 E0.09395
G1 X98.8719 Y113.6319 E0.14092
G1 X99.5279 Y114.7023 E0.18790
G1 X100.3431 Y115.6569 E0.23487
G1 X101.2977 Y116.4721 E0.28184
G1 X102.3681 Y117.1281 E0.32882
G1 X103.5279 Y117.6085 E0.37579
G1 X104.7485 Y117.9015 E0.42277
G1 X106 Y118 E0.46974
G1 X114 Y118 E0.76909
;WIPE: retraction while moving, then the rest at standstill
G1 X112 Y118 E0.56909 F1800
G1 E-0.03091 F1800
G0 Z0.6 F600
G0 X100 Y122 F3000 ; travel
G0 Z0.2 F600
G1 E0.76909 F1500 ; re-prime
G92 E0
M83 ; relative extrusion from here on
M221 S110 ; flow override
G1 X120 Y122 E0.74836 F1800
M221 S100
G4 P300 ; programmed stop
G1 X120 Y126 E0.14967 F900
G1 X100 Y126 E0.74836 F1800
G1 E-0.80000 F1800 ; final retraction
G0 Z10 F600
M107
M104 S0
M84
