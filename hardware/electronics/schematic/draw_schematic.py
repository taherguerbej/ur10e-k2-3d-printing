#!/usr/bin/env python3
"""Preliminary schematic: cell 24 V -> safety relay -> head fuse -> SKR Mini E3 V3.0 -> Sprite Pro loads.

PRELIMINARY, not a manufacturing drawing. Values marked 'est.' are estimates (see power_budget.md);
board-internal parts (MOSFETs, pull-up, TMC2209) are drawn as BTT documents them [btt-repo SCH], simplified.
  python3 draw_schematic.py   ->  sprite_pro_power_schematic.svg / .png
"""
import schemdraw
import schemdraw.elements as elm

schemdraw.config(fontsize=10, unit=2.2)


def head_branch(d, x, top, bottom, load, label_load, gate_label, extra=None):
    """+24 V rail at y=top -> load -> [extra] -> low-side N-MOSFET -> 0 V rail at y=bottom."""
    d.add(elm.Dot().at((x, top)))
    d.add(elm.Line().down().at((x, top)).length(0.6))
    d.add(load.down().label(label_load, loc='bottom', ofst=0.15))
    if extra is not None:
        d.add(extra)
    yd = d.here[1]
    q = d.add(elm.NFet(bulk=False).theta(0).anchor('drain').at((x, yd)).reverse().label(gate_label, loc='right', fontsize=8, ofst=(0.2, 0)))
    d.add(elm.Line().at(q.source).toy(bottom))
    d.add(elm.Dot())
    return q


with schemdraw.Drawing(show=False) as d:
    d.add(elm.Label().at((0, 3.0)).label('PRELIMINARY - paper design, not verified on hardware (Projet 3A -- S9)', fontsize=11,
                                         halign='left'))
    TOP, BOT = 0.0, -10.0
    # --- supply and protection
    src = d.add(elm.SourceV().up().at((0, BOT)).toy(TOP).label('PSU\n24 V DC\n>= 150 W\n(design)', loc='bottom'))
    d.add(elm.Line().right().length(0.5))
    d.add(elm.Fuse().right().label('F1 10 A\nMCB / fuse\n(design)'))
    d.add(elm.Switch().right().label('K1 NO\nsafety relay\n(UR System Stop\n+ cell E-stop)'))
    d.add(elm.Fuse().right().label('F2 4 A T\nhead 24 V\n(design)'))
    d.add(elm.Line().right().length(1.0))
    d.add(elm.Dot().label('+24V_HEAD', loc='top'))
    x_rail0 = d.here[0]
    d.add(elm.Line().right().length(20.5))
    d.add(elm.Line().at((0, BOT)).right().tox(x_rail0 + 20.5))
    d.add(elm.Label().at((x_rail0 + 2.2, BOT - 0.6)).label('0 V (SKR GND)', fontsize=9))
    # SKR VIN
    xv = x_rail0 + 1.0
    d.add(elm.Dot().at((xv, TOP)))
    d.add(elm.Capacitor(polar=True).down().at((xv, TOP)).toy(BOT).label('SKR VIN\n(F 20 A + bulk C\non board)', loc='bottom'))
    d.add(elm.Dot())
    # --- head loads (inside the Sprite: + side is ONE common net, pins A11 B11 A12 B12)
    xh = x_rail0 + 5.0
    head_branch(d, xh, TOP, BOT, elm.Resistor(), 'R_heater\n24 V 40 W (retail)\n~14.4 Ohm est.',
                'HE0\nPC8\nWSF3085',
                extra=elm.Fuse().down().label('TCO\nthermal cutoff\nin HEAT- only\n(on block)', loc='bottom', ofst=0.15))
    head_branch(d, xh + 6.0, TOP, BOT, elm.Motor(), 'K-FAN\npart fan 24 V', 'FAN0\nPC6')
    head_branch(d, xh + 11.0, TOP, BOT, elm.Motor(), 'FAN\nheatsink 24 V\n(auto > 50 C)', 'FAN1\nPC7')
    d.add(elm.Label().at((xh - 1.2, TOP + 1.3)).label('Sprite Pro head: heater + and both fans + = one net (IDC A11 B11 A12 B12)',
                                                        fontsize=9, halign='left'))
    d.add(elm.Label().at((xh - 1.2, BOT + 1.0)).label('switched returns: HEAT- A9 B9 A10 B10, K-FAN- A8, FAN- B8',
                                                        fontsize=9, halign='left'))
    # --- K1 coil driven by UR safety output
    y2 = BOT - 4.0
    d.add(elm.Label().at((0, y2 + 2.2)).label('K1 coil: UR control box configurable safety output "System Stop" (24 V, OSSD) '
                                              'in series with the cell E-stop (NC). Relay contact opens -> head 24 V off.',
                                              fontsize=9, halign='left'))
    d.add(elm.Line().right().at((0, y2)).length(1.0).label('UR safety out', loc='top'))
    d.add(elm.Button(nc=True).right().label('cell E-stop\n(NC)'))
    d.add(elm.Inductor2().right().label('K1 coil\n(24 V, force-guided\ncontacts)'))
    d.add(elm.Line().right().length(1.0))
    d.add(elm.Ground())
    # --- thermistor divider and extruder motor (signal side)
    y3 = y2 - 4.5
    d.add(elm.Label().at((-1.5, y3 + 1.8)).label('Signals', fontsize=10, halign='left'))
    d.add(elm.Vdd().at((1.0, y3 + 0.4)).label('3.3 V'))
    d.add(elm.Resistor().down().at((1.0, y3 + 0.4)).label('4.7 k\n(on SKR)', loc='bottom'))
    d.add(elm.Dot().label('TH0 -> PA0', loc='right'))
    d.add(elm.Thermistor().down().label('NTC 100 k\n"3950" (retail)\nMarlin type: test', loc='bottom'))
    d.add(elm.Ground())
    d.add(elm.Label().at((6.5, y3 - 0.6)).label('extruder motor: 2 coils (A2,B2) and (A3,B3) -> EM header\n'
                                                'TMC2209 UART addr 3, 650 mA RMS start (rating unknown: label/measure)',
                                                fontsize=9, halign='left'))
    d.add(elm.Label().at((6.5, y3 - 2.2)).label('PE: head chassis IDC A1 B1 -> green-yellow -> robot flange / cell PE',
                                                fontsize=9, halign='left'))
    d.save('sprite_pro_power_schematic.svg')
    d.save('sprite_pro_power_schematic.png', dpi=110)
print('ok')
