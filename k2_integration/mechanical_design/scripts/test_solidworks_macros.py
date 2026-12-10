#!/usr/bin/env python3
"""Runs the SolidWorks macros in LibreOffice Basic against a mock API, then replays the recorded calls in CadQuery.

What this shows: the Basic code runs to the end, reads the tables, calls only members that the mock knows with the right
number of arguments, and the recorded sketches, extrusions, cuts, fillets and placements give the same geometry as the
STEP files. What it does NOT show: that SOLIDWORKS accepts these calls. Output: validation/solidworks_macro_test.md"""
import csv
import math
import os
import re
import shutil
import signal
import subprocess
import sys
import tempfile
from xml.sax.saxutils import escape

import cadquery as cq
import numpy as np

import k2cad as k
import stepio

SW = os.path.join(k.ROOT, 'solidworks')
MODULES = ['K2Common', 'GenerateParts', 'BuildAssemblies', 'UpdateParameters', 'ExportAndValidate']
CHANGED = {'motor_ear_pitch': 44.6, 'clamp_slot_d': 7.5}              # entered through macro 3, one with a decimal comma
HEAD = 'Option VBASupport 1\n'
PLATFORM = '''
Public gSel As Long, gSel1 As Object, gSel2 As Object, gX As Double, gY As Double, gZ As Double, gFlip As Long, gRefuse As Boolean, gPart() As String
Public Sub Mk(s As String)
    Dim f As Integer
    f = FreeFile
    Open "{log}" For Append As #f
    Print #f, s
    Close #f
End Sub
Public Function HostApplication() As Object
    Set HostApplication = New MkApp
End Function
Public Function MacroFolder() As String
    MacroFolder = "{sw}/"
End Function
Public Function SaveLocal(model As Object, path As String) As Boolean
    Dim e As Long, w As Long
    If gRefuse Then
        SaveLocal = False
        LogFail "save " & path
        Exit Function
    End If
    SaveLocal = model.Extension.SaveAs(path, 0, 1, Nothing, e, w)
End Function
Public Function OpenNative(path As String) As Object
    Dim e As Long, w As Long, t As Long
    t = 1
    If UCase(Right(path, 6)) = "SLDASM" Then t = 2
    Set OpenNative = swApp.OpenDoc6(path, t, 1, "", e, w)
End Function
Public Sub Notify(s As String)
    Mk "END|" & Replace(s, Chr(13) & Chr(10), " ")
End Sub
Public Sub RunAll()
    On Error GoTo bad
    gFlip = 2
    Mk "MACRO|GenerateParts"
    Main_GenerateParts
    Mk "MACRO|BuildAssemblies"
    Main_BuildAssemblies
    Mk "MACRO|ExportAndValidate"
    Main_ExportAndValidate
    Mk "MACRO|UpdateParameters"
    If InitK2("UpdateParameters") Then
        LoadParameters
        StoreValue "motor_ear_pitch", "44,6"
        StoreValue "clamp_slot_d", "7.5"
        RebuildAll
        Finish "Update parameters"
    End If
    FileCopy OutDir & "BuildAssemblies.log", OutDir & "keep_BuildAssemblies.txt"
    FileCopy OutDir & "GenerateParts.log", OutDir & "keep_GenerateParts.txt"
    Mk "MACRO|NoLocalSaving"
    gRefuse = True
    Main_BuildAssemblies
    Main_GenerateParts
    Mk "DONE"
    StarDesktop.terminate
    Exit Sub
bad:
    Mk "ERROR|" & Err & "|" & Error & "|line " & Erl
    StarDesktop.terminate
End Sub
'''


def xba(name, code):
    return ('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE script:module PUBLIC "-//OpenOffice.org//DTD OfficeDocument 1.0//EN" "module.dtd">\n'
            f'<script:module xmlns:script="http://openoffice.org/2000/script" script:name="{name}" script:language="StarBasic">{escape(code)}</script:module>\n')


def run_macros(tmp):
    """Copy of the project tables in tmp, profile with the macros and the mock; returns the call log."""
    proj = os.path.join(tmp, 'mechanical_design')
    shutil.copytree(os.path.join(SW, 'data'), os.path.join(proj, 'solidworks', 'data'))
    shutil.copy(os.path.join(SW, 'config.ini'), os.path.join(proj, 'solidworks'))
    os.symlink(os.path.join(k.ROOT, 'cad'), os.path.join(proj, 'cad'))
    log = os.path.join(tmp, 'calls.log')
    so = shutil.which('soffice')
    if not so:
        raise SystemExit('LibreOffice (soffice) is not installed: macro test skipped')
    prof = ['--headless', '--norestore', '--nologo', '-env:UserInstallation=file://' + os.path.join(tmp, 'profile')]
    subprocess.run([so] + prof + ['--terminate_after_init'], timeout=120, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)   # creates the profile
    lib = os.path.join(tmp, 'profile', 'user', 'basic', 'Standard')
    os.makedirs(lib, exist_ok=True)
    mods = {'K2Platform': HEAD + PLATFORM.format(log=log, sw=os.path.join(proj, 'solidworks'))}
    for m in MODULES:
        s = open(os.path.join(SW, m + '.bas'), encoding='latin-1').read()
        s = re.sub(r'(?m)^Attribute .*\n', '', s).replace('Sep = "\\"', 'Sep = "/"')
        if m == 'GenerateParts':                                      # the mock body needs to know the part
            s = s.replace('    Dim b As Variant, m As Variant, g As Variant, i As Long, e As Double, v As Double\n',
                          '    Dim b As Variant, m As Variant, g As Variant, i As Long, e As Double, v As Double\n    gPart = c\n')
        mods[m] = HEAD + s
    for part in open(os.path.join(SW, 'test', 'mock_solidworks.txt')).read().split('@@ ')[1:]:
        n, body = part.split('\n', 1)
        mods[n.strip()] = 'Option VBASupport 1\nOption Compatible\nOption ClassModule\n' + body
    for n, s in mods.items():
        open(os.path.join(lib, n + '.xba'), 'w').write(xba(n, s))
    el = ''.join(f' <library:element library:name="{n}"/>\n' for n in mods)
    open(os.path.join(lib, 'script.xlb'), 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE library:library PUBLIC "-//OpenOffice.org//DTD OfficeDocument 1.0//EN" "library.dtd">\n'
                                                    f'<library:library xmlns:library="http://openoffice.org/2000/library" library:name="Standard" library:readonly="false" library:passwordprotected="false">\n{el}</library:library>\n')
    open(os.path.join(lib, 'dialog.xlb'), 'w').write('<?xml version="1.0" encoding="UTF-8"?>\n<!DOCTYPE library:library PUBLIC "-//OpenOffice.org//DTD OfficeDocument 1.0//EN" "library.dtd">\n'
                                                     '<library:library xmlns:library="http://openoffice.org/2000/library" library:name="Standard" library:readonly="false" library:passwordprotected="false"/>\n')
    pr = subprocess.Popen([so] + prof + ['macro:///Standard.K2Platform.RunAll'], start_new_session=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        pr.wait(float(os.environ.get('K2_MACRO_TIMEOUT', 600)))
    except subprocess.TimeoutExpired:                                 # a Basic compile error waits in an invisible dialog
        os.killpg(pr.pid, signal.SIGKILL); pr.wait()
        print('LibreOffice timed out')
    logs = os.path.join(proj, 'solidworks', 'output')
    return open(log).read().splitlines() if os.path.exists(log) else [], {n: open(os.path.join(logs, n)).read() for n in sorted(os.listdir(logs)) if n.endswith(('.log', '.txt'))} if os.path.isdir(logs) else {}


def to_model(pl, ofs, u, v):
    """Sketch metres -> model mm, the inverse of the sketch axes of SOLIDWORKS (Front, Top, Right)."""
    return 1000 * np.array([(u, v, ofs), (u, ofs, -v), (ofs, v, -u)][pl - 1])


def replay_parts(log):
    out, s, sk, edge = {}, None, None, None
    for ln in log:
        c = ln.split('|'); a = c[0]
        if a == 'NEW':
            s = None
        elif a == 'SKETCH':
            sk = dict(pl=int(c[1]), ofs=float(c[2]), line=[], circ=[])
        elif a == 'LINE':
            sk['line'].append([float(x) for x in c[1:]])
        elif a == 'CIRCLE':
            sk['circ'].append([float(x) for x in c[1:]])
        elif a in ('EXTRUDE', 'CUT'):
            d = 1000 * float(c[1]); n = np.array([(0, 0, 1), (0, 1, 0), (1, 0, 0)][sk['pl'] - 1], float)
            if sk['circ']:
                u, v, r = sk['circ'][0]
                w = cq.Wire.makeCircle(1000 * r, cq.Vector(*to_model(sk['pl'], sk['ofs'], u, v)), cq.Vector(*n))
            else:
                for i, l in enumerate(sk['line']):                    # the loop must close exactly
                    assert max(abs(l[2] - sk['line'][(i + 1) % len(sk['line'])][0]), abs(l[3] - sk['line'][(i + 1) % len(sk['line'])][1])) < 1e-12
                w = cq.Wire.makePolygon([cq.Vector(*to_model(sk['pl'], sk['ofs'], l[0], l[1])) for l in sk['line']], close=True)
            w = w.moved(cq.Location(cq.Vector(*(-n * d / 2))))
            t = cq.Workplane(obj=cq.Solid.extrudeLinear(w, [], cq.Vector(*(n * d))))
            s = t if s is None else s.union(t) if a == 'EXTRUDE' else s.cut(t)
        elif a == 'EDGE':
            edge = 1000 * np.array([float(x) for x in c[1:]])
        elif a == 'FILLET':
            p = cq.Vertex.makeVertex(*edge)
            e = min(s.edges().vals(), key=lambda q: q.distance(p))
            assert e.distance(p) < .05
            s = cq.Workplane(obj=s.val().fillet(1000 * float(c[1]), [e]))
        elif a == 'SAVE' and c[1].endswith('.SLDPRT') and '/parts/' in c[1]:
            out[os.path.basename(c[1])[:-7]] = s
    return out


def replay_assemblies(log):
    out, cur, comp = {}, {}, None
    for ln in log:
        c = ln.split('|')
        if c[0] == 'NEW':
            cur = {}
        elif c[0] == 'INSERT':
            comp = os.path.basename(c[1]).rsplit('.', 1)[0]; cur[comp] = dict(xf=None, mates=[], fixed=False)
        elif c[0] == 'PLACE':
            cur[comp]['xf'] = np.array([float(x) for x in c[1:]])
        elif c[0] == 'MATE':
            cur[comp]['mates'].append((c[1], c[2]))
        elif c[0] == 'FIX' and comp:
            cur[comp]['fixed'] = True
        elif c[0] == 'SAVE' and c[1].endswith('.SLDASM') and '/assemblies/' in c[1]:
            out[os.path.basename(c[1])[:-7]] = cur
    return out


def main():
    tmp = tempfile.mkdtemp(prefix='k2_sw_')
    log, logs = run_macros(tmp)
    if '--keep' in sys.argv:
        print('kept', tmp)
    for l in log:
        if l.startswith(('ERROR', 'END', 'DONE')):
            print(l)
    if not log or log[-1] != 'DONE':
        for n, t in logs.items():
            print('==', n, '\n'.join(t.splitlines()[-6:]))
        raise SystemExit('the macros did not run to the end; last calls: ' + ' / '.join(log[-4:]))
    P, rows, ok = k.Params(), [], True
    m = [i for i, l in enumerate(log) if l.startswith('MACRO')] + [len(log)]
    for title, part in (('GenerateParts', log[m[0]:m[1]]), ('UpdateParameters', log[m[3]:m[4]])):
        got = replay_parts(part)
        Q = P if title == 'GenerateParts' else k.Params([f'{a}={b}' for a, b in CHANGED.items()])      # macro 3: same change made in Python
        for n in P.parts:
            a, b = k.build_custom(Q, n).val(), got[n].val() if n in got else None
            if b is None:
                rows.append((title, n, 'missing', False)); ok = False; continue
            common = sum(s.Volume() for s in cq.Workplane(obj=a).intersect(cq.Workplane(obj=b)).solids().vals())
            dv = max(abs(a.Volume() - b.Volume()), abs(a.Volume() - common)) / a.Volume()
            good = dv < 1e-4 and b.isValid() and len(b.Solids()) == 1
            rows.append((title, n, f'{b.Volume():.1f} mm3, difference from the Python solid {100 * dv:.4f} %', good)); ok &= good
    asm = replay_assemblies(log[m[1]:m[2]])
    R = list(csv.DictReader(open(os.path.join(SW, 'data', 'placements.csv'))))
    for a in sorted({r['assembly'] for r in R}):
        want = {}
        for path, q, loc in (k.toolhead(P) if a == 'K2_Toolhead_Complete' else k.robot_assembly(P, [c for c, v in k.CONFIGS.items() if v[1] == a][0])[0]).walk():
            want[q.name] = (q.shape.val().moved(loc).Center(), q)
        worst, who, n, rot = 0.0, '', 0, 0
        for r in (r for r in R if r['assembly'] == a):
            d = asm[a + '__' + r['subassembly']][r['component']]
            x = d['xf']; M = np.eye(4); M[:3, :3] = x[:9].reshape(3, 3).T; M[:3, 3] = 1000 * x[9:12]
            src = os.path.join(k.ROOT, 'cad', 'assemblies' if r['source_folder'] == 'assembly_specific' else '', r['source_folder'], r['component'] + '.step')
            c = stepio.read_assembly(src)[0][1].Center()
            p = M @ [c.x, c.y, c.z, 1]
            e = np.linalg.norm(p[:3] - np.array(want[r['component'].split('__')[0]][0].toTuple()))
            worst, who = max((worst, who), (e, r['component'])); n += 1
            same = np.allclose(M, np.eye(4), atol=1e-7); rot += not same
            ok &= (d['mates'] == [('1', '1'), ('2', '2'), ('3', '3')]) if same else d['fixed']
        roots = asm.get(a, {})
        good = worst < .01 and n == len(want) and len(roots) == len({r['subassembly'] for r in R if r['assembly'] == a}) and all(len(v['mates']) == 3 for v in roots.values())
        rows.append(('BuildAssemblies', a, f'{n} of {len(want)} components in {len(roots)} sub-assemblies, largest position error {worst:.4f} mm ({who}), {rot} fixed, the others with 3 plane mates', good)); ok &= good
    end = [l for l in log[m[4]:] if l.startswith('END')]
    good = len(end) == 2 and '1 failure' in end[0] and f'0 failure(s), {len(P.parts) + 1} warning' in end[1] and not any(l.startswith('SAVE') for l in log[m[4]:])
    rows.append(('All', 'installation that refuses local files', 'macro 2 stops with one message, macro 1 leaves the parts open', good)); ok &= good
    logs = {n: t for n, t in logs.items() if n not in ('BuildAssemblies.log', 'GenerateParts.log')}        # those two now hold the refusal scenario
    fails = [l for t in logs.values() for l in t.splitlines() if l.startswith(('FAILED', 'WARNING')) and 'motor_ear_pitch' not in l]   # that warning is expected
    ok &= not fails
    txt = ['# SolidWorks macro test against a mock API', '', 'Generated by `scripts/test_solidworks_macros.py`. **The macros have not been run in SOLIDWORKS.**', '',
           'The unchanged macro sources (except the path separator) ran in LibreOffice Basic with a mock of the SOLIDWORKS objects. The recorded API calls were replayed in CadQuery and compared with the project geometry. '
           'Macro 3 was tested with the changes motor_ear_pitch = 44.6 and clamp_slot_d = 7.5. The mock also places one family of reference planes on the wrong side at first, to exercise the correction of the macro.', '',
           'This shows that the code runs, reads the tables and describes the right geometry. It does not show that SOLIDWORKS accepts every call; the mock signatures come from the API documentation as we know it.', '',
           '| Macro | Item | Result | |', '|---|---|---|---|'] + [f'| {a} | {b} | {c} | {"pass" if d else "**FAIL**"} |' for a, b, c, d in rows]
    txt += ['', f'Failures and warnings in the macro logs: {len(fails)}.'] + ['- ' + f for f in fails]
    open(os.path.join(k.ROOT, 'validation', 'solidworks_macro_test.md'), 'w').write('\n'.join(txt) + '\n')
    for r in rows:
        print('pass' if r[3] else 'FAIL', *r[:3])
    print(*fails, sep='\n')
    if '--keep' not in sys.argv:
        shutil.rmtree(tmp)
    sys.exit(not ok)


if __name__ == '__main__':
    main()
