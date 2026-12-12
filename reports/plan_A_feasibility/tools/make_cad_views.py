#!/usr/bin/env python3
"""Vues CAO du rapport, légendées en français. Réutilise la CAO et le moteur de rendu de k2_integration/mechanical_design/scripts (non modifiés).

  make_cad_views.py SORTIE [vue ...]     à lancer avec le Python de l'environnement CAO (cadquery, vtk, numpy, Pillow)"""
import sys
from pathlib import Path
S = Path('/home/guerbej/Projet_3A/k2-integration-worktree/k2_integration/mechanical_design/scripts'); sys.path.insert(0, str(S)); sys.dont_write_bytecode = True
import k2cad as k                                                     # noqa: E402
import render_figures as r                                            # noqa: E402
from PIL import Image, ImageDraw                                      # noqa: E402
O = Path(sys.argv[1]); r.FIG = str(O); UP = r.UP
T = dict(
    air_duct='Conduit d’air (imprimé)', bracket_axial_bridge='Support A1 « pont axial »', bracket_l='Support A2 en L', bracket_offset='Support A3 déporté', cable_clamp='Serre-câble', carrier='Structure porteuse sur mesure (aluminium)',
    ceramic_heater='Élément chauffant céramique', extruder_front_shell='Coque avant de l’extrudeur', extruder_rear_housing='Carter arrière de l’extrudeur', fan_heatbreak_4004110136='Ventilateur du dissipateur', fan_motor_4004110135_option='Ventilateur moteur (option)',
    fan_part_blower_4010='Turbine de refroidissement de la pièce', filament_drive_gears_concept='Engrenages d’entraînement', filament_guide_a1='Guide du tube PTFE', filament_guide_a2='Guide du tube PTFE', filament_guide_a3='Guide du tube PTFE', filament_sensor_4001090035='Capteur de filament',
    flange_dowel_6mm='Pion Ø 6 mm', harness='Faisceau 24 V et RS-232', hotend_adapter_board='Carte d’adaptation de la tête chauffante', hotend_heatsink='Dissipateur (côté froid)', idler_lever_concept='Levier presseur', locating_pins_3mm='2 pions Ø 3 mm', motor_4004100081='Moteur en boucle fermée 4004100081',
    original_carrier_concept='Support moulé d’origine', original_fan_module_4004110137='Module ventilateur d’origine', pcb_cover='Capot de la carte', pcb_spacers='Entretoises M3', pcb_tray='Plateau isolant', ptfe_connector_4004010261='Raccord du tube PTFE', ptfe_tube='Tube PTFE 4/2 mm',
    screws_extruder_motor='Vis extrudeur–moteur', screws_flange='4 vis M6', screws_tab='4 vis M5', screws_gauge_carrier='Vis de la plaque de jauge', screws_hotend_carrier='Vis du dissipateur', sigma_coupling_plate='Plaque d’accouplement SIGMA', silicone_sock_concept='Manchon isolant',
    strain_gauge_plate_4001010038='Plaque à jauge de contrainte', toolhead_board_4002010056='Carte électronique K2 4002010056', unicorn_nozzle_with_heatbreak='Buse Unicorn (barrière thermique intégrée)', ur10e_flange_reference='Bride outil de l’UR10e')
L = lambda ns: [(n, T[n]) for n in ns]                                # noqa: E731
LAB = r.label


def lab(im, sc, names, fs, width): return LAB(im, sc, names, fs, title=None, note=None, width=width).crop((0, 40, im.size[0] + 2 * width, im.size[1] + 80))


def out(im, n): im.save(O / f'{n}.png', optimize=True); print(n, im.size, flush=True)      # noqa: E704


def exploded(P, th):
    a = k.toolhead(P, variant='original'); sc = r.Scene(r.placed(a, 1.0), ((-1.5, 1, -.7), UP), (1700, 1450), 1.03)
    out(lab(sc.image(), sc, L(['original_carrier_concept', 'original_fan_module_4004110137', 'motor_4004100081', 'extruder_rear_housing', 'extruder_front_shell', 'strain_gauge_plate_4001010038', 'hotend_heatsink', 'ceramic_heater', 'silicone_sock_concept', 'unicorn_nozzle_with_heatbreak', 'fan_heatbreak_4004110136', 'hotend_adapter_board', 'toolhead_board_4002010056', 'ptfe_connector_4004010261', 'idler_lever_concept', 'filament_sensor_4001090035']), 38, 520), 'tete_origine_eclatee')
    sc = r.Scene(r.placed(th, 1.0), ((-1.5, 1, -.7), UP), (1750, 1500), 1.03)
    out(lab(sc.image(), sc, L(['carrier', 'motor_4004100081', 'extruder_rear_housing', 'extruder_front_shell', 'filament_drive_gears_concept', 'strain_gauge_plate_4001010038', 'hotend_heatsink', 'ceramic_heater', 'silicone_sock_concept', 'unicorn_nozzle_with_heatbreak', 'fan_heatbreak_4004110136', 'fan_part_blower_4010', 'air_duct', 'pcb_tray', 'toolhead_board_4002010056', 'pcb_cover', 'ptfe_connector_4004010261', 'idler_lever_concept', 'filament_sensor_4001090035']), 38, 520), 'tete_plan_a_eclatee')


def assembled(P, th):
    it = r.placed(th); sc = r.Scene(it, (r.FL, UP), (1000, 1150)); out(lab(sc.image(), sc, L(['ptfe_connector_4004010261', 'extruder_front_shell', 'carrier', 'hotend_heatsink', 'fan_heatbreak_4004110136', 'silicone_sock_concept', 'unicorn_nozzle_with_heatbreak', 'air_duct', 'fan_part_blower_4010', 'pcb_cover']), 46, 480), 'tete_avant')
    sc = r.Scene([i for i in it if i[0] != 'pcb_cover'], ((-1, -1.25, -.8), UP), (1000, 1150)); out(lab(sc.image(), sc, L(['pcb_tray', 'toolhead_board_4002010056', 'carrier', 'motor_4004100081', 'fan_heatbreak_4004110136', 'silicone_sock_concept', 'fan_part_blower_4010']), 46, 480), 'tete_arriere')


def section(P, th):
    it = [i for i in r.placed(th) if i[0] not in ('pcb_cover', 'fan_part_blower_4010', 'air_duct', 'blower_bracket')]
    sc = r.Scene(it, ((1, 0, 0), UP), (1000, 1250), 1.05, clip=((0, 0, 0), (-1, 0, 0)), box=[[0, y, z] for y in (-62, 20) for z in (-22, P.tip_z + 2)]); im = sc.image()
    ImageDraw.Draw(im).line([sc.px((0, 0, -22)), sc.px((0, 0, P.tip_z - 1.5))], fill=(242, 80, 30), width=int(1.75 * sc.size[1] / sc.h))
    pts = [((0, 0, -2), 'Raccord du tube PTFE'), ((0, 0, P.gear_z), 'Point de pincement des engrenages'), ((0, 3, P.gauge_top_z + .7), 'Plaque à jauge de contrainte'), ((0, 8, P.hs_bottom_z - 12), 'Dissipateur, côté froid'), ((0, 0, P.hs_bottom_z + 1.5), 'Barrière thermique : seul le tube mince traverse'),
           ((0, 5, P.hs_bottom_z + 18), 'Chauffe céramique et manchon, côté chaud'), ((0, 0, P.tip_z), 'Pointe de la buse = TCP'), ((0, P.car_rear_y + 3, P.hs_bottom_z - 6), 'Structure porteuse'), ((0, -30, 11), 'Moteur'), ((0, P.tray_front_y - 7, -5), 'Carte électronique')]
    out(lab(im, sc, pts, 36, 440), 'coupe_filament')


def mountings(P, th):
    V = {'axial': ((1.2, -1.5, -.35), UP), 'lbracket': ((-1.2, 1.5, -.35), UP), 'offset': ((1.2, 1.5, -.35), UP)}; tr = {'axial': 'A1, pont axial', 'lbracket': 'A2, support en L', 'offset': 'A3, plaque déportée'}; its = []
    for c, (br, _, _) in k.CONFIGS.items():
        it = r.placed(k.robot_assembly(P, c)[0]); its.append((c, it)); sc = r.Scene(it, V[c], (1000, 1250), 1.04); sc.image().save(O / f'montage_{c}.png', optimize=True)
        if c == 'axial':
            out(lab(sc.image(), sc, L(['ur10e_flange_reference', 'sigma_coupling_plate', br, 'carrier', 'filament_guide_a1', 'ptfe_tube', 'harness', 'pcb_cover', 'extruder_front_shell', 'motor_4004100081', 'hotend_heatsink', 'unicorn_nozzle_with_heatbreak', 'fan_part_blower_4010']), 38, 460), 'montage_a1_legende')
            ex = r.Scene(r.placed(k.robot_assembly(P, c)[0], 1.0), V[c], (1500, 1750), 1.02); out(lab(ex.image(), ex, L([br, 'carrier', 'filament_guide_a1', 'sigma_coupling_plate', 'ur10e_flange_reference', 'screws_flange', 'screws_tab', 'flange_dowel_6mm', 'extruder_front_shell', 'extruder_rear_housing', 'motor_4004100081', 'hotend_heatsink', 'unicorn_nozzle_with_heatbreak', 'strain_gauge_plate_4001010038', 'fan_part_blower_4010', 'toolhead_board_4002010056', 'pcb_cover', 'locating_pins_3mm']), 42, 520), 'montage_a1_eclate')
    W, H = 760, 1050; im = Image.new('RGB', (3 * W, H + 150), 'white'); d = ImageDraw.Draw(im); bx = [[-60, y, z] for y in (-60, 135) for z in (-60, 175)]
    for i, (c, it) in enumerate(its):
        sc = r.Scene([x for x in it if x[0] not in ('ptfe_tube', 'harness')], ((1, 0, 0), UP), (W, H), 1.0, box=bx); im.paste(sc.image(), (i * W, 70)); t = k.robot_assembly(P, c)[2]; a, b = sc.px((0, 0, -55)), sc.px((0, 0, 172)); x0 = i * W
        for y in range(int(a[1]), int(b[1]), 22): d.line([(x0 + a[0], 70 + y), (x0 + a[0], 83 + y)], fill=(37, 125, 224), width=3)
        d.text((x0 + 18, 12), tr[c], fill=r.INK, font=r.font(38, True)); d.text((x0 + 18, H + 74), f'buse à {t[2] + P.tip_z:.1f} mm sous la bride'.replace('.', ','), fill=r.INK, font=r.font(31)); d.text((x0 + 18, H + 110), f'et à {t[1]:.1f} mm de son axe'.replace('.', ','), fill=r.INK, font=r.font(31))
    out(im, 'montages_profil')


P = k.Params(); th = k.toolhead(P); A = dict(exploded=exploded, assembled=assembled, section=section, mountings=mountings)
for n in sys.argv[2:] or A: A[n](P, th)
