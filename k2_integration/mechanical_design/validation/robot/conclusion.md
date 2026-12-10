## What we conclude

**Recommended: A1, the axial bridge.** A2 stays as the fallback. A3 is not worth pursuing.

| Criterion | A1 axial | A2 L-bracket | A3 offset |
|---|---|---|---|
| Nozzle to flange axis | 0 mm: turning the head about the nozzle costs no arm motion | 68 mm | 107 mm |
| Wrist freedom | no collision at any wrist angle | 1.9 % of the angles blocked | 9.6 % blocked |
| Moment about the flange axis | 0.14 N·m | 0.29 N·m | 0.52 N·m |
| Distance flange to nozzle | 159.5 mm, the longest | 135.5 mm | 82.5 mm |
| Filament | tube turns 90° in 45 mm: tight, radius 25 mm | nearly straight, radius 60 mm | nearly straight, radius 60 mm |
| Access to the toolhead screws | all free | front screws behind the blower | one side behind the board |
| 30° tilted raster, full bed width | 7 of 8 lines | 8 of 8 | 8 of 8 |

**Choose A2 instead if** the filament does not slide easily through the 25 mm bend of A1 (checklist E7), or if the demonstration needs 30° tilt over the full width of the bed.

What the sensitivity shows:

- **The choice does not depend on the missing dimensions.** In every variant A1 keeps a free wrist and reaches the whole bed. Only the TCP height moves, between 149 and 169 mm, and it will be calibrated anyway.
- **The air duct decides the tilt, not the bracket.** At 8 mm above the tip we keep 22.5° in the worst direction, at 3 mm only 6.5°. Without duct 37.5°. Creality's own fan module allows 0.5°: do not buy it for tilted printing.
- **A longer motor** only shifts A3 (TCP 8 mm further out). A1 and A2 do not change.

Not covered: real masses, cable stiffness, vibration, calibration error, and whether the parts fit.
