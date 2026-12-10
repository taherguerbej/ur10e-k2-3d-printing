#!/usr/bin/env python3
"""Figures of the project (figures/*.png): labelled views, exploded views, assembly steps, section, orthographic views,
measurement guides. Offscreen VTK; labels are placed from projected part centres. Drawn from the same CAD as the STEP files."""
import os
import sys

import cadquery as cq
import numpy as np
import vtk
from PIL import Image, ImageDraw, ImageFont
from vtk.util.numpy_support import vtk_to_numpy

import k2cad as k

FIG = os.path.join(k.ROOT, 'figures')
INK, MUTE, LINE = (25, 25, 25), (102, 102, 102), (120, 120, 120)
FONT = '/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf'
BOLD = '/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf'
NOTE = 'Conceptual geometry, no component measured. Not for manufacture.'
_cache = {}


def font(s, b=False):
    return ImageFont.truetype(BOLD if b else FONT, s)


def mesh(shape):
    key = id(shape)
    if key not in _cache:
        pts = vtk.vtkPoints(); cells = vtk.vtkCellArray()
        v, t = shape.tessellate(0.08, 0.25)
        for p in v:
            pts.InsertNextPoint(*p.toTuple())
        for tri in t:
            cells.InsertNextCell(3)
            for i in tri:
                cells.InsertCellPoint(i)
        pd = vtk.vtkPolyData(); pd.SetPoints(pts); pd.SetPolys(cells)
        lines = vtk.vtkAppendPolyData()
        for e in shape.Edges():
            try:
                n = 2 if e.geomType() == 'LINE' else 14
                ps = vtk.vtkPoints()
                for p in e.positions(np.linspace(0, 1, n)):
                    ps.InsertNextPoint(*p.toTuple())
                pl = vtk.vtkCellArray(); pl.InsertNextCell(n)
                for i in range(n):
                    pl.InsertCellPoint(i)
                q = vtk.vtkPolyData(); q.SetPoints(ps); q.SetLines(pl); lines.AddInputData(q)
            except Exception:                                    # degenerate edge: no line, the face is still drawn
                pass
        lines.Update()
        _cache[key] = (shape, pd, lines.GetOutput())
    return _cache[key][1:]


class Scene:
    """items: [(name, cq.Shape placed, colour, opacity)]. view = (direction from target to camera, up)."""

    def __init__(self, items, view, size=(1500, 1100), margin=1.12, clip=None, box=None):
        self.size = size
        self.ren = vtk.vtkRenderer(); self.ren.SetBackground(1, 1, 1)
        self.win = vtk.vtkRenderWindow(); self.win.SetOffScreenRendering(1); self.win.SetMultiSamples(8)
        self.win.AddRenderer(self.ren); self.win.SetSize(*size)
        pts = []
        self.actors, self.tags = [], []
        for idx, (name, s, c, o) in enumerate(items):
            pd, ed = mesh(s)
            for data, col, isedge in ((pd, c, False), (ed, tuple(x * .35 for x in c), True)):
                if data.GetNumberOfPoints() == 0:
                    continue
                if clip is not None:
                    pl = vtk.vtkPlane(); pl.SetOrigin(*clip[0]); pl.SetNormal(*clip[1])
                    f = vtk.vtkClipPolyData(); f.SetInputData(data); f.SetClipFunction(pl); f.Update(); data = f.GetOutput()
                m = vtk.vtkPolyDataMapper(); m.SetInputData(data); m.ScalarVisibilityOff()
                if not isedge:
                    m.SetResolveCoincidentTopologyToPolygonOffset()
                a = vtk.vtkActor(); a.SetMapper(m); p = a.GetProperty(); p.SetColor(*col); p.SetOpacity(o)
                if isedge:
                    p.SetLineWidth(1.3); p.SetLighting(False)
                else:
                    p.SetAmbient(.28); p.SetDiffuse(.75); p.SetSpecular(.08)
                self.ren.AddActor(a); self.actors.append(a); self.tags.append((idx, isedge))
            b = s.BoundingBox()
            pts += [[x, y, z] for x in (b.xmin, b.xmax) for y in (b.ymin, b.ymax) for z in (b.zmin, b.zmax)]
        d, up = (np.array(v, float) for v in view)
        d /= np.linalg.norm(d)
        r = np.cross(up, d); r /= np.linalg.norm(r); u = np.cross(d, r)
        pts = np.array(pts if box is None else box, float)
        P, Q = pts @ r, pts @ u
        c = r * (P.max() + P.min()) / 2 + u * (Q.max() + Q.min()) / 2 + d * (pts @ d).mean()
        cam = self.ren.GetActiveCamera(); cam.ParallelProjectionOn()
        cam.SetFocalPoint(*c); cam.SetPosition(*(c + d * 2000)); cam.SetViewUp(*u)
        self.h = max((Q.max() - Q.min()), (P.max() - P.min()) * size[1] / size[0]) * margin
        cam.SetParallelScale(self.h / 2); self.ren.ResetCameraClippingRange()
        lk = vtk.vtkLightKit(); lk.AddLightsToRenderer(self.ren)
        self.r, self.u, self.c = r, u, c
        self.win.Render()
        self.main = self._grab()
        self._pick([i[0] for i in items])

    def _grab(self):
        w = vtk.vtkWindowToImageFilter(); w.SetInput(self.win); w.SetInputBufferTypeToRGB(); w.ReadFrontBufferOff(); w.Update()
        o = w.GetOutput(); x, y, _ = o.GetDimensions()
        return vtk_to_numpy(o.GetPointData().GetScalars()).reshape(y, x, -1)[::-1].copy()

    def _pick(self, names):
        """Second pass in flat identifier colours: where is each part visible? Labels then point at a visible spot."""
        self.win.SetMultiSamples(0)
        for a, (i, isedge) in zip(self.actors, self.tags):
            pr = a.GetProperty(); pr.SetLighting(False); pr.SetOpacity(1); pr.SetAmbient(1); pr.SetDiffuse(0); pr.SetSpecular(0); a.SetVisibility(not isedge)
            n = i + 1; pr.SetColor((n % 16) * 16 / 255, (n // 16) * 16 / 255, .5)
        self.win.Render()
        g = self._grab().astype(int)
        self.seen = {}
        for i, nm in enumerate(names):
            n = i + 1
            m = (abs(g[..., 0] - (n % 16) * 16) < 5) & (abs(g[..., 1] - (n // 16) * 16) < 5) & (abs(g[..., 2] - 128) < 5)
            ys, xs = np.nonzero(m)
            if len(xs) < 12:
                continue
            j = np.argmin(np.hypot(xs - np.median(xs), ys - np.median(ys)))
            self.seen[nm] = (float(xs[j]), float(ys[j]))
        self.win.Finalize()

    def px(self, p):
        s = self.size[1] / self.h
        v = np.array(p, float) - self.c
        return (self.size[0] / 2 + v @ self.r * s, self.size[1] / 2 - v @ self.u * s)

    def image(self):
        return Image.fromarray(self.main).convert('RGB')


def label(im, sc, names, fs=19, col=None, title=None, note=NOTE, width=370):
    """Put labels in two side columns. names: [(point or part name, text)] or with a third item 'L'/'R' to force a side."""
    W, H = im.size
    out = Image.new('RGB', (W + 2 * width, H + 84), 'white'); out.paste(im, (width, 60))
    d = ImageDraw.Draw(out); f = font(fs)
    items = []
    for n in names:
        if isinstance(n[0], str) and n[0] not in sc.seen:
            continue                                             # hidden in this view: no label
        p = sc.seen[n[0]] if isinstance(n[0], str) else sc.px(n[0])
        items.append([p[0] + width, p[1] + 60, n[1], n[2] if len(n) > 2 else None])
    items.sort(key=lambda i: i[0])
    free = [i for i in items if i[3] is None]
    nl = max(0, len(items) // 2 - sum(i[3] == 'L' for i in items))
    for j, i in enumerate(free):
        i[3] = 'L' if j < nl else 'R'
    for side in 'LR':
        c = sorted((i for i in items if i[3] == side), key=lambda i: i[1])
        if not c:
            continue
        hh = [fs * 1.22 * len(wrap(d, i[2], f, width - 46)) + 7 for i in c]
        gap = [0] + [(a + b) / 2 for a, b in zip(hh, hh[1:])]
        ys = [max(i[1], 70) for i in c]
        for j in range(1, len(ys)):
            ys[j] = max(ys[j], ys[j - 1] + gap[j])
        over = ys[-1] - (H + 30)
        if over > 0:
            ys[-1] -= over
            for j in range(len(ys) - 2, -1, -1):
                ys[j] = min(ys[j], ys[j + 1] - gap[j + 1])
        for i, y in zip(c, ys):
            lines = wrap(d, i[2], f, width - 46)
            wd = max(d.textlength(l, font=f) for l in lines)
            x = width - 26 - wd if side == 'L' else W + width + 26
            for m, l in enumerate(lines):
                d.text((x if side == 'R' else width - 26 - d.textlength(l, font=f), y - fs * .62 * len(lines) + m * fs * 1.22), l, fill=INK, font=f)
            xa = width - 18 if side == 'L' else W + width + 18
            d.line([(xa, y), (xa + (34 if side == 'L' else -34), y), (i[0], i[1])], fill=LINE, width=2)
            d.ellipse([i[0] - 4, i[1] - 4, i[0] + 4, i[1] + 4], fill=INK)
    finish(d, out, title, note)
    return out


def finish(d, im, title, note):
    if title:
        d.text((20, 12), title, fill=INK, font=font(28, True))
    if note:
        d.text((20, im.size[1] - 30), note, fill=MUTE, font=font(17))


def wrap(d, s, f, w):
    out, cur = [], ''
    for t in s.split():
        if d.textlength((cur + ' ' + t).strip(), font=f) > w and cur:
            out.append(cur); cur = t
        else:
            cur = (cur + ' ' + t).strip()
    return out + [cur]


def placed(node, explode=0.0, skip=(), only=None, opacity=None):
    """Placed items of an assembly tree, exploded like the STEP files."""
    out = []

    def go(n, loc):
        here = loc * cq.Location(cq.Vector(*(np.array(n.explode, float) * explode))) * n.loc
        for q in n.parts:
            if q.name in skip or (only and q.name not in only):
                continue
            e = np.array(getattr(q, 'explode_parent', q.explode), float) * explode
            s = q.shape.val().moved(here * cq.Location(cq.Vector(*e)) * getattr(q, 'loc', cq.Location()))
            out.append((q.name, s, q.color, (opacity or {}).get(q.name, 1.0)))
        for c in n.children:
            go(c, here)
    go(node, cq.Location())
    return out


# view directions in frame K (z points down to the nozzle, so "up" is -z)
UP = (0, 0, -1)
FL, FR, RL = (-1, 1.5, -.75), (1, 1.5, -.75), (-1, -1.5, -.75)
TXT = {}


def texts(node):
    return {q.name: q.label for _, q, _ in node.walk()}


def save(im, n):
    im.save(os.path.join(FIG, n + '.png'), optimize=True); print('figures/' + n + '.png', im.size)


def fig_toolhead(P, th):
    T = texts(th)
    it = placed(th)
    for nm, view, names in [('toolhead_front', FL, ['ptfe_connector_4004010261', 'extruder_front_shell', 'idler_lever_concept', 'carrier', 'strain_gauge_plate_4001010038', 'hotend_heatsink', 'fan_heatbreak_4004110136',
                                                    'fan_motor_4004110135_option', 'silicone_sock_concept', 'unicorn_nozzle_with_heatbreak', 'air_duct', 'fan_part_blower_4010', 'pcb_cover']),
                            ('toolhead_rear', (-1, -1.25, -.8), ['pcb_tray', 'toolhead_board_4002010056', 'board_connectors_concept', 'carrier', 'motor_4004100081', 'pcb_spacers', 'fan_heatbreak_4004110136', 'silicone_sock_concept', 'fan_motor_4004110135_option', 'fan_part_blower_4010'])]:
        items = [i for i in it if not (nm.endswith('rear') and i[0] == 'pcb_cover')]
        sc = Scene(items, (view, UP), (1150, 1150))
        ttl = 'K2 Plus toolhead on our carrier, front view' if 'front' in nm else 'K2 Plus toolhead, rear view, board cover removed'
        save(label(sc.image(), sc, [(n, T[n]) for n in names], title=ttl), nm)


def fig_exploded(P, th):
    T = texts(th)
    it = placed(th, 1.0)
    names = [i[0] for i in it if i[0] not in ('gear_rings_concept', 'reduction_gear_concept', 'idler_spring_concept', 'board_connectors_concept', 'hotend_adapter_connectors_concept', 'motor_encoder_board_concept', 'fan_tab', 'filament_guide_concept')]
    sc = Scene(it, ((-1.5, 1, -.7), UP), (2100, 1650), 1.04)
    save(label(sc.image(), sc, [(n, T[n]) for n in names], 20, title='K2 Plus toolhead, exploded'), 'toolhead_exploded')


def fig_mountings(P):
    ims = []
    V = {'axial': ((1.2, -1.5, -.35), UP), 'lbracket': ((-1.2, 1.5, -.35), UP), 'offset': ((1.2, 1.5, -.35), UP)}
    for cfg, (br, _, ttl) in k.CONFIGS.items():
        root = k.robot_assembly(P, cfg)[0]
        T = texts(root)
        sc = Scene(placed(root), V[cfg], (1150, 1300), 1.06)
        g = [n for n in T if n.startswith('filament_guide_a')][0]
        names = ['ur10e_flange_reference', 'sigma_coupling_plate', br, 'carrier', g, 'ptfe_tube', 'harness', 'cable_clamp', 'pcb_cover', 'extruder_front_shell', 'motor_4004100081', 'hotend_heatsink', 'unicorn_nozzle_with_heatbreak', 'fan_part_blower_4010']
        im = label(sc.image(), sc, [(n, T[n]) for n in names], 20, title=ttl)
        save(im, 'mounting_' + cfg)
        ims.append((ttl, placed(root)))
        ex = Scene(placed(root, 1.0), V[cfg], (1700, 1700), 1.03)
        nm = [br, 'carrier', g, 'cable_clamp', 'sigma_coupling_plate', 'ur10e_flange_reference', 'screws_flange', 'screws_tab', 'flange_dowel_6mm', 'extruder_front_shell', 'extruder_rear_housing', 'motor_4004100081', 'hotend_heatsink', 'silicone_sock_concept',
              'ceramic_heater', 'unicorn_nozzle_with_heatbreak', 'strain_gauge_plate_4001010038', 'fan_heatbreak_4004110136', 'fan_part_blower_4010', 'air_duct', 'pcb_tray', 'toolhead_board_4002010056', 'pcb_cover', 'locating_pins_3mm', 'pcb_spacers']
        save(label(ex.image(), ex, [(n, T[n]) for n in nm], 20, title=ttl + ', exploded'), 'mounting_' + cfg + '_exploded')
    # same scale, side view
    W, H = 760, 1050
    out = Image.new('RGB', (3 * W, H + 100), 'white'); d = ImageDraw.Draw(out)
    bx = [[-60, y, z] for y in (-60, 135) for z in (-60, 175)]
    for i, (ttl, it) in enumerate(ims):
        it = [x for x in it if x[0] not in ('ptfe_tube', 'harness')]
        sc = Scene(it, ((1, 0, 0), UP), (W, H), 1.0, box=bx)
        im = sc.image(); out.paste(im, (i * W, 60))
        root, loc, t = k.robot_assembly(P, list(k.CONFIGS)[i])
        a, b = sc.px((0, 0, 0)), sc.px((0, t[1], t[2] + P.tip_z))
        x0 = i * W
        for s in range(60, int(sc.px((0, 0, -55))[1]), 1):
            pass
        ax0, ax1 = sc.px((0, 0, -55)), sc.px((0, 0, 172))
        for yy in range(int(ax0[1]), int(ax1[1]), 22):
            d.line([(x0 + ax0[0], 60 + yy), (x0 + ax0[0], 60 + yy + 13)], fill=(37, 125, 224), width=2)
        d.text((x0 + 18, 14), ttl, fill=INK, font=font(25, True))
        zt = t[2] + P.tip_z
        d.text((x0 + 18, 60 + H - 4), f'nozzle {zt:.1f} mm below the flange, {t[1]:.1f} mm beside its axis', fill=INK, font=font(19))
    finish(d, out, None, None)
    save(out, 'mountings_side_view')


def fig_section(P, th):
    it = [(n, s, c, o) for n, s, c, o in placed(th) if n not in ('pcb_cover', 'fan_part_blower_4010', 'air_duct', 'blower_bracket')]
    rod = k.cyl('z', 0, 0, -22, P.tip_z - 1.5, 1.75).val()
    sc = Scene(it, ((1, 0, 0), UP), (1150, 1250), 1.05, clip=((0, 0, 0), (-1, 0, 0)), box=[[0, y, z] for y in (-62, 20) for z in (-22, P.tip_z + 2)])
    im = sc.image()
    dr = ImageDraw.Draw(im)
    a, b = sc.px((0, 0, -22)), sc.px((0, 0, P.tip_z - 1.5))
    dr.line([a, b], fill=(242, 80, 30), width=int(1.75 * sc.size[1] / sc.h))
    pts = [((0, 0, -2), 'PTFE push-in connector'), ((0, 0, 8), 'Filament guide above the gears (concept)'), ((0, 0, P.gear_z), 'Gripping point of the drive gears'), ((0, 0, 28.5), 'Filament guide below the gears (concept)'),
           ((0, 3, P.gauge_top_z + .7), 'Strain-gauge plate between extruder and hotend'), ((0, 0, P.gauge_bottom_z - 3), 'Tube of the one-piece nozzle enters the carrier'), ((0, 8, P.hs_bottom_z - 12), 'Heatsink, cold side'),
           ((0, 0, P.hs_bottom_z + 1.5), 'Air gap: only the thin tube and the ceramic cross it'), ((0, 5, P.hs_bottom_z + 18), 'Ceramic heater and sleeve, hot side'), ((0, 0, P.tip_z), 'Nozzle tip = TCP'),
           ((0, P.car_rear_y + 3, P.hs_bottom_z - 6), 'Our carrier holds the heatsink'), ((0, -30, 11), 'E-motor'), ((0, P.tray_front_y - 7, -5), 'Toolhead board on its tray')]
    save(label(im, sc, pts, 20, title='Section through the filament axis (orange: 1.75 mm filament)'), 'section_filament_path')


STEPS = [('1. Extruder: gears, idler, sensor, front shell', ['extruder_rear_housing', 'gear_rings_concept', 'reduction_gear_concept', 'filament_drive_gears_concept', 'idler_lever_concept', 'idler_spring_concept', 'filament_sensor_4001090035', 'filament_guide_concept', 'ptfe_connector_4004010261', 'extruder_front_shell']),
         ('2. Strain-gauge plate on the heatsink, 2 screws', ['strain_gauge_plate_4001010038', 'screws_hotend_gauge', 'hotend_heatsink', 'ceramic_heater', 'silicone_sock_concept', 'unicorn_nozzle_with_heatbreak']),
         ('3. Plate and hotend on the carrier, 4 + 2 screws', ['carrier', 'screws_gauge_carrier', 'screws_hotend_carrier']),
         ('4. Motor through the carrier, extruder in front, 2 long screws', ['motor_4004100081', 'motor_encoder_board_concept', 'motor_pinion_concept', 'screws_extruder_motor', '@1']),
         ('5. Heatbreak fan, hotend adapter board', ['fan_heatbreak_4004110136', 'fan_tab', 'hotend_adapter_board', 'hotend_adapter_connectors_concept']),
         ('6. Spacers, tray and toolhead board', ['pcb_spacers', 'screws_tray', 'pcb_tray', 'toolhead_board_4002010056', 'board_connectors_concept', 'screws_board']),
         ('7. Part-cooling blower and duct, motor fan (option)', ['fan_part_blower_4010', 'blower_bracket', 'air_duct', 'fan_motor_4004110135_option']),
         ('8. Plug the harness, close the board cover', ['pcb_cover'])]


def fig_steps(P, th):
    L = {i[0]: i for i in placed(th)}
    E = {i[0]: i for i in placed(th, .55)}
    W, H = 760, 700
    out = Image.new('RGB', (4 * W, 2 * (H + 56) + 90), 'white'); d = ImageDraw.Draw(out)
    d.text((20, 12), 'Assembly of the toolhead: new parts of each step in colour, earlier parts in grey', fill=INK, font=font(30, True))
    have = []
    bx = [[x, y, z] for x in (-66, 60) for y in (-92, 62) for z in (-30, P.tip_z + 12)]
    for i, (t, ns) in enumerate(STEPS):
        new = [n for n in ns if n != '@1'] + (STEPS[0][1] if '@1' in ns else [])
        old = [n for n in have if n not in new]
        if i == 1:
            old = []
        items = [(n, L[n][1], (.80, .80, .82), 1.0) for n in old] + [((E if i > 0 else L)[n]) for n in new]
        view = ((-1, -1.35, -.75), UP) if i in (5, 7) else (FR, UP) if i == 6 else (FL, UP)
        sc = Scene(items, view, (W, H), 1.14)
        x, y = (i % 4) * W, 60 + (i // 4) * (H + 56)
        out.paste(sc.image(), (x, y + 46))
        d.text((x + 20, y + 14), t, fill=INK, font=font(19, True))
        if i != 0:
            have += [n for n in new if n not in have]
    finish(d, out, None, NOTE)
    save(out, 'assembly_steps_toolhead')
    # mounting steps, A1
    root = k.robot_assembly(P, 'axial')[0]
    A = {i[0]: i for i in placed(root)}
    th_names = [q.name for _, q, _ in th.walk()] + ['pcb_spacers', 'screws_tray']
    seq = [('9. SIGMA plate on the flange: dowel, 4 x M6', ['ur10e_flange_reference', 'sigma_coupling_plate', 'flange_dowel_6mm', 'screws_flange']),
           ('10. Bracket A1 on the tab, 4 x M5', ['bracket_axial_bridge', 'screws_tab']),
           ('11. Toolhead between the cheeks, 2 pins, 6 x M3', ['screws_bracket_carrier', 'locating_pins_3mm'] + th_names),
           ('12. Tube, harness, supports', ['ptfe_tube', 'harness', 'filament_guide_a1', 'screws_filament_guide', 'cable_clamp', 'screws_cable_clamp'])]
    out = Image.new('RGB', (4 * W, H + 250), 'white'); d = ImageDraw.Draw(out)
    d.text((20, 12), 'Mounting on the robot (A1 shown)', fill=INK, font=font(30, True))
    have = []
    for i, (t, ns) in enumerate(seq):
        items = [(n, A[n][1], (.80, .80, .82), 1.0) for n in have] + [A[n] for n in ns]
        sc = Scene(items, ((1.2, -1.5, -.35), UP), (W, H + 100), 1.0, box=[[x, y, z] for x in (-50, 50) for y in (-60, 70) for z in (-70, 165)])
        out.paste(sc.image(), (i * W, 106)); d.text((i * W + 20, 72), t, fill=INK, font=font(19, True)); have += ns
    finish(d, out, None, NOTE)
    save(out, 'assembly_steps_robot')


def fig_ortho(P):
    for cfg, (_, _, ttl) in k.CONFIGS.items():
        root, _, t = k.robot_assembly(P, cfg)
        it = [i for i in placed(root) if i[0] not in ('ptfe_tube', 'harness')]
        W, H = 720, 900
        out = Image.new('RGB', (3 * W, H + 110), 'white'); d = ImageDraw.Draw(out)
        b = [s.BoundingBox() for _, s, _, _ in it]
        lo = np.array([min(x.xmin for x in b), min(x.ymin for x in b), min(x.zmin for x in b)]); hi = np.array([max(x.xmax for x in b), max(x.ymax for x in b), max(x.zmax for x in b)])
        c, R = (lo + hi) / 2, np.ptp([lo, hi], axis=0).max() / 2 + 14
        bx = [[c[0] + i * R * .8, c[1] + j * R * .8, c[2] + l * R] for i in (-1, 1) for j in (-1, 1) for l in (-1, 1)]
        for i, (nm, v, up) in enumerate([('Front (tool0 -y)', (0, -1, 0), UP), ('Side (tool0 +x)', (1, 0, 0), UP), ('From the nozzle side', (0, 0, 1), (0, 1, 0))]):
            sc = Scene(it, (v, up), (W, H), 1.0, box=bx)
            out.paste(sc.image(), (i * W, 60)); d.text((i * W + 16, 58), nm, fill=INK, font=font(19, True))
            ppm = H / sc.h
            if i == 0:
                d.line([(20, H + 50), (20 + 50 * ppm, H + 50)], fill=INK, width=3); d.text((24, H + 24), '50 mm', fill=INK, font=font(17))
        finish(d, out, f'{ttl}: {hi[0]-lo[0]:.0f} x {hi[1]-lo[1]:.0f} x {hi[2]-lo[2]:.0f} mm (x, y, z) with flange reference, nozzle at ({0.0 + t[0]:.1f}, {t[1]:.1f}, {t[2] + P.tip_z:.1f}) mm in tool0', NOTE)
        save(out, 'orthographic_' + cfg)


def fig_original(P):
    a, b = k.toolhead(P, variant='original'), k.toolhead(P)
    T = texts(a)
    sc = Scene(placed(a, 1.0), ((-1.5, 1, -.7), UP), (1900, 1500), 1.04)
    n = ['original_carrier_concept', 'original_fan_module_4004110137', 'motor_4004100081', 'extruder_rear_housing', 'extruder_front_shell', 'strain_gauge_plate_4001010038', 'hotend_heatsink', 'ceramic_heater', 'silicone_sock_concept', 'unicorn_nozzle_with_heatbreak',
         'fan_heatbreak_4004110136', 'hotend_adapter_board', 'toolhead_board_4002010056', 'screws_extruder_motor', 'screws_gauge_carrier', 'screws_hotend_carrier', 'ptfe_connector_4004010261', 'idler_lever_concept', 'filament_sensor_4001090035']
    save(label(sc.image(), sc, [(i, T[i]) for i in n], 20, title='Original K2 Plus toolhead, reconstruction from the official guides'), 'original_head_exploded')


def dim(d, p, q, txt, off=(0, 0), col=(37, 125, 224), fs=20):
    p = (p[0] + off[0], p[1] + off[1]); q = (q[0] + off[0], q[1] + off[1])
    d.line([p, q], fill=col, width=3)
    v = np.array(q) - p; L = np.hypot(*v) or 1; v = v / L; n = np.array([-v[1], v[0]])
    for e, s in ((np.array(p), 1), (np.array(q), -1)):
        d.polygon([tuple(e), tuple(e + s * v * 12 + n * 5), tuple(e + s * v * 12 - n * 5)], fill=col)
    m = (np.array(p) + q) / 2
    f = font(fs, True); w = d.textlength(txt, font=f)
    d.rectangle([m[0] - w / 2 - 5, m[1] - fs * .7, m[0] + w / 2 + 5, m[1] + fs * .65], fill='white', outline=col, width=2)
    d.text((m[0] - w / 2, m[1] - fs * .62), txt, fill=INK, font=f)


def fig_measure(P, th):
    """Four panels with the checklist identifiers on the geometry."""
    L = {i[0]: i for i in placed(th)}
    W, H = 1000, 900

    def panel(names, view, up, title, dims, box=None, margin=1.35, pts=()):
        sc = Scene([L[n] for n in names], (view, up), (W, H), margin, box=box)
        im = sc.image(); d = ImageDraw.Draw(im)
        for p, q, t, o in dims:
            dim(d, sc.px(p), sc.px(q), t, o)
        for p, t, o in pts:
            x, y = sc.px(p); f = font(20, True); w = d.textlength(t, font=f)
            d.line([(x, y), (x + o[0], y + o[1])], fill=(37, 125, 224), width=2); d.ellipse([x - 4, y - 4, x + 4, y + 4], fill=(37, 125, 224))
            d.rectangle([x + o[0] - w / 2 - 5, y + o[1] - 14, x + o[0] + w / 2 + 5, y + o[1] + 13], fill='white', outline=(37, 125, 224), width=2)
            d.text((x + o[0] - w / 2, y + o[1] - 12), t, fill=INK, font=f)
        d.text((16, 12), title, fill=INK, font=font(23, True))
        return im
    yR = P.ext_rear_y; mx, mz, r = P.motor_axis_x, P.motor_axis_z, P.motor_body_d / 2
    e1, e2 = (P.ear1_x, yR, P.ear1_z), (P.ear2_x, yR, P.ear2_z)
    x2, z0, z1, yf, yb = P.hs_w / 2, P.gauge_bottom_z, P.hs_bottom_z, P.hs_front_y, P.hs_back_y
    X, Y = P.extruder_width / 2, P.extruder_front_y
    hs = ['hotend_heatsink', 'silicone_sock_concept', 'unicorn_nozzle_with_heatbreak']
    ex = ['extruder_front_shell', 'extruder_rear_housing', 'ptfe_connector_4004010261', 'idler_lever_concept']
    sx = P.hs_front_scr_x / 2
    A = panel(['motor_4004100081', 'motor_pinion_concept'], (0, 1, 0), UP, 'Motor, front face', [
        ((mx - r, 0, mz), (mx + r, 0, mz), 'M1', (0, 250)), (e1, e2, 'M3', (0, 0)), ((mx - 8, 0, mz), (mx + 8, 0, mz), 'M4', (0, -115))], pts=[((mx, 0, mz), 'M5 teeth, diameter', (170, -260))])
    B = panel(['motor_4004100081', 'motor_encoder_board_concept', 'motor_pinion_concept'], (1, 0, 0), UP, 'Motor, side', [
        ((0, P.motor_rear_y, mz), (0, yR, mz), 'M2 with board', (0, 330)), ((0, yR, mz), (0, yR + 16, mz), 'M5', (0, 200)), ((0, yR - P.motor_ear_t, mz), (0, yR, mz), 'M3 t', (0, -330))])
    C = panel(ex, (0, 1, 0), UP, 'Extruder, front', [
        ((-X, 0, 30), (X, 0, 30), 'E1 width', (0, 50)), ((X, 0, P.extruder_top_z), (X, 0, 30), 'E3', (45, 0)), (e1, e2, 'cover screws = M3', (0, 0))],
        pts=[((-P.gear_x, 0, P.gear_z), 'E4 gears', (-210, 130)), ((0, 0, -4), 'E6 tube connector', (-240, -50)), ((mx, 0, mz), 'E5 motor axis to filament axis', (170, -90))])
    D = panel(ex, (1, 0, 0), UP, 'Extruder, side', [((0, yR, 30), (0, Y, 30), 'E1 depth', (0, 50)), ((0, 0, -5), (0, Y, -5), 'E2', (0, -45))], pts=[((0, 0, -5), 'filament axis', (150, -110))])
    E_ = panel(hs, (0, 1, 0), UP, 'Hotend, front', [
        ((-x2, 0, z0), (x2, 0, z0), 'H1 w', (0, -60)), ((x2, 0, z0), (x2, 0, z1), 'H1 h', (70, 0)), ((-sx, 0, P.hs_scr_z), (sx, 0, P.hs_scr_z), 'H4', (0, 0)), ((x2, 0, z1), (x2, 0, P.tip_z), 'H5', (70, 0)),
        ((-P.sock_d / 2, 0, 85), (P.sock_d / 2, 0, 85), 'H6', (0, 0)), ((-x2, 0, P.sock_bottom_z), (-x2, 0, P.tip_z), 'H7', (-40, 0)), ((-x2, 0, z0 - P.nozzle_tube_top), (-x2, 0, z0), 'H8', (-60, 0))])
    F = panel(hs, (1, 0, 0), UP, 'Hotend, side (measure H1 d and H1 h first)', [
        ((0, yb, z0), (0, yf, z0), 'H1 d', (0, -60)), ((0, yb, z1), (0, 0, z1), 'H2', (0, 40)), ((0, 0, z0 + 3), (0, P.hs_top_scr_y, z0 + 3), 'H3', (0, 20))])
    g = ['strain_gauge_plate_4001010038']
    cx, gy1, gy2 = P.gauge_corner_x / 2, P.gauge_corner_y_1, P.gauge_corner_y_2
    G = panel(g, (0, 0, -1), (0, -1, 0), 'Strain-gauge plate, from above', [
        ((-P.gauge_length / 2, P.gauge_width / 2, 0), (P.gauge_length / 2, P.gauge_width / 2, 0), 'G1', (0, 55)), ((-cx, gy2, 0), (cx, gy2, 0), 'G4 x', (0, -95)), ((cx, gy2, 0), (cx, gy1, 0), 'G4 y', (110, 0)),
        ((-P.hs_top_scr_x / 2, P.hs_top_scr_y, 0), (P.hs_top_scr_x / 2, P.hs_top_scr_y, 0), 'H3 pitch', (0, 0))], pts=[((0, 0, 0), 'G2 thickness, hole diameter', (0, -80))], margin=1.5)
    # board in frame K at the tray
    T = P.tray_front_y - P.tray_t - P.pcb_standoff
    hh = [(x, T, P.pcb_centre_z + z) for x, z in P.holes()]
    I = panel(['toolhead_board_4002010056', 'board_connectors_concept'], (0, -1, 0), UP, 'Toolhead board, component side', [
        ((-P.pcb_w / 2, T, P.pcb_centre_z + P.pcb_h / 2), (P.pcb_w / 2, T, P.pcb_centre_z + P.pcb_h / 2), 'B1 w', (0, 70)), ((-P.pcb_w / 2, T, P.pcb_centre_z - P.pcb_h / 2), (-P.pcb_w / 2, T, P.pcb_centre_z + P.pcb_h / 2), 'B1 h', (60, 0)),
        (hh[0], hh[1], 'B2', (0, 0)), (hh[1], hh[2], 'B2', (0, 0)), (hh[2], hh[3], 'B2', (0, 0)), (hh[3], hh[0], 'B2', (0, 0))], pts=[((0, T, P.pcb_centre_z - 18), 'B3 connector height', (0, 130))], margin=1.5)
    for nm, ps in (('measure_motor_extruder', [A, B, C, D]), ('measure_hotend_plate_board', [E_, F, G, I])):
        out = Image.new('RGB', (2 * W, 2 * H + 40), 'white')
        for i, im in enumerate(ps):
            out.paste(im, ((i % 2) * W, (i // 2) * H))
        d = ImageDraw.Draw(out); d.line([(W, 0), (W, 2 * H)], fill=(220, 220, 220), width=2); d.line([(0, H), (2 * W, H)], fill=(220, 220, 220), width=2)
        d.text((16, 2 * H + 8), 'Codes refer to docs/measurement_checklist.md. Shapes are conceptual: measure the real part, not the drawing.', fill=MUTE, font=font(18))
        save(out, nm)


def main():
    os.makedirs(FIG, exist_ok=True)
    P = k.Params(); th = k.toolhead(P)
    todo = {'toolhead': lambda: fig_toolhead(P, th), 'exploded': lambda: fig_exploded(P, th), 'mountings': lambda: fig_mountings(P), 'section': lambda: fig_section(P, th),
            'steps': lambda: fig_steps(P, th), 'ortho': lambda: fig_ortho(P), 'original': lambda: fig_original(P), 'measure': lambda: fig_measure(P, th)}
    for n in sys.argv[1:] or todo:
        todo[n]()


if __name__ == '__main__':
    main()
