Attribute VB_Name = "GenerateParts"
Option Explicit
' MACRO 1. Builds our own parts (brackets A1, A2, A3, carrier, PCB tray and cover, cable and tube supports, duct) as
' native parts: one named sketch and one named extrusion, cut or fillet per line of data\features.csv.
' Run: Main_GenerateParts. Result: output\parts\*.SLDPRT and output\GenerateParts.log
'
' Every extrusion is a MID-PLANE extrusion from a reference plane placed at the middle of the feature. Its direction
' therefore never matters, which removes the usual "cut went the wrong way" error of generated macros.

Private planeKey() As String
Private planeFeat() As Object
Private nPlanes As Long

Public Sub Main_GenerateParts()
    If Not InitK2("GenerateParts") Then Exit Sub
    LoadParameters
    BuildAllParts
    Finish "Generate custom parts"
End Sub

Public Sub BuildAllParts()
    Dim L() As String, n As Long, i As Long, c() As String
    MakeFolder OutDir & "parts"
    n = ReadLines(DataDir() & "parts.csv", L)
    For i = 2 To n
        c = Split(L(i), ",")
        BuildPart c
    Next i
End Sub

Public Sub BuildPart(c() As String)
    ' c: part, title, frame, material, volume, xmin, ymin, zmin, xmax, ymax, zmax, feature count
    Dim model As Object, F() As String, n As Long, i As Long, r() As String, done As Long, cfg As String
    LogLine "--- " & c(0) & ": " & c(1)
    Set model = swApp.NewDocument(PartTemplate, 0, 0, 0)
    If model Is Nothing Then
        LogFail c(0) & ": no new part. Check part_template in config.ini"
        Exit Sub
    End If
    nPlanes = 0
    n = ReadLines(DataDir() & "features.csv", F)
    For i = 2 To n
        r = Split(F(i), ",")
        If r(0) = c(0) Then
            If BuildFeature(model, r) Then
                done = done + 1
            Else
                LogFail c(0) & " / " & r(1) & ": feature not created"
            End If
        End If
    Next i
    cfg = model.ConfigurationManager.ActiveConfiguration.Name
    On Error Resume Next
    model.SetMaterialPropertyName2 cfg, "SOLIDWORKS Materials", c(3)
    On Error GoTo 0
    AddText model, "Description", c(1)
    AddText model, "Project", "Projet 3A -- S9, Plan A native K2 toolhead"
    AddText model, "Status", "CONCEPT - not for manufacture, interfaces not measured"
    AddText model, "Frame", c(2)
    model.ForceRebuild3 False
    CheckPart model, c, done
    If LocalSave Then
        SaveLocal model, OutDir & "parts" & Sep & c(0) & ".SLDPRT"
        swApp.CloseDoc model.GetTitle
    Else                                                            ' the user saves it: File > Save to This PC, or to the platform
        LogWarn c(0) & ": left open and NOT saved. Save it with this name"
    End If
End Sub

' r: part, feature, operation, shape, axis, arguments
Private Function BuildFeature(model As Object, r() As String) As Boolean
    Dim a() As String, p(1 To 40) As Double, q() As String, n As Long, i As Long, p0 As Double, p1 As Double
    Dim ax As String, pl As Object, sk As Object, ft As Object
    BuildFeature = False
    a = Split(r(5), ";")
    ax = r(4)
    If r(3) = "edge" Then
        BuildFeature = BuildFillet(model, ax, Ev(a(0)), Ev(a(1)), Ev(a(2)), Ev(a(3)), r(1))
        Exit Function
    End If
    If r(3) = "box" Then                                            ' x0;x1;y0;y1;z0;z1 -> rectangle in XY
        ax = "z": p0 = Ev(a(4)): p1 = Ev(a(5))
        p(1) = Ev(a(0)): p(2) = Ev(a(2))
        p(3) = Ev(a(1)): p(4) = Ev(a(2))
        p(5) = Ev(a(1)): p(6) = Ev(a(3))
        p(7) = Ev(a(0)): p(8) = Ev(a(3))
        n = 4
    ElseIf r(3) = "cyl" Then                                        ' a;b;p0;p1;d
        p(1) = Ev(a(0)): p(2) = Ev(a(1)): p0 = Ev(a(2)): p1 = Ev(a(3)): p(3) = Ev(a(4))
        n = 1
    Else                                                            ' poly: p0;p1;a|b;a|b;...
        p0 = Ev(a(0)): p1 = Ev(a(1))
        n = UBound(a) - 1
        For i = 1 To n
            q = Split(a(i + 1), "|")
            p(2 * i - 1) = Ev(q(0)): p(2 * i) = Ev(q(1))
        Next i
    End If
    Set pl = PlaneAt(model, ax, (p0 + p1) / 2)
    If pl Is Nothing Then Exit Function
    model.ClearSelection2 True
    pl.Select2 False, 0
    model.SketchManager.InsertSketch True
    Set sk = model.SketchManager.ActiveSketch
    If sk Is Nothing Then Exit Function
    model.SketchManager.AddToDB = True                              ' exact coordinates, no snapping
    If r(3) = "cyl" Then
        DrawCircle model, sk, ax, p(1), p(2), (p0 + p1) / 2, p(3) / 2
    Else
        DrawLoop model, sk, ax, p, n, (p0 + p1) / 2
    End If
    model.SketchManager.AddToDB = False
    If FullyDefine Then
        On Error Resume Next
        model.SketchManager.FullyDefineSketch True, True, 1023, True, 1, Nothing, 1, Nothing, 1, 1
        On Error GoTo 0
    End If
    model.SketchManager.InsertSketch True                           ' close the sketch
    Set ft = model.FeatureByPositionReverse(0)
    ft.Name = "Sk " & r(1)
    model.ClearSelection2 True
    ft.Select2 False, 0
    Set ft = Extrude(model, r(2) = "cut", Abs(p1 - p0) * MM)
    If ft Is Nothing Then Exit Function
    ft.Name = r(1)
    BuildFeature = True
End Function

' Mid-plane extrusion or cut of the selected sketch, total depth d in metres.
Private Function Extrude(model As Object, isCut As Boolean, d As Double) As Object
    Dim ft As Object
    Set ft = Nothing
    If Not isCut Then
        Set ft = model.FeatureManager.FeatureExtrusion3(True, False, False, 6, 0, d, 0, False, False, False, False, 0, 0, _
            False, False, False, False, True, False, True, 0, 0, False)
    Else
        On Error Resume Next                                        ' FeatureCut4: recent releases; FeatureCut3: older ones
        Set ft = model.FeatureManager.FeatureCut4(True, False, False, 6, 0, d, 0, False, False, False, False, 0, 0, _
            False, False, False, False, False, False, True, False, False, False, 0, 0, False, False)
        If ft Is Nothing Then
            Set ft = model.FeatureManager.FeatureCut3(True, False, False, 6, 0, d, 0, False, False, False, False, 0, 0, _
                False, False, False, False, False, False, True, False, False, False, 0, 0, False)
        End If
        On Error GoTo 0
    End If
    Set Extrude = ft
End Function

' Reference plane normal to an axis at a signed position in mm. Planes are reused within a part.
Private Function PlaneAt(model As Object, ax As String, pos As Double) As Object
    Dim w As Long, i As Long, key As String, basePl As Object, ft As Object, opt As Long, tries As Long
    w = 1
    If ax = "y" Then w = 2
    If ax = "x" Then w = 3
    key = ax & Str(Round(pos, 6))
    For i = 1 To nPlanes
        If planeKey(i) = key Then
            Set PlaneAt = planeFeat(i)
            Exit Function
        End If
    Next i
    Set basePl = DefaultPlane(model, w)
    If Abs(pos) < 0.000001 Then
        Set ft = basePl
    Else
        opt = 8                                                     ' distance constraint
        If pos < 0 Then opt = 8 + 256                               ' + flip
        For tries = 1 To 2
            model.ClearSelection2 True
            basePl.Select2 False, 0
            model.FeatureManager.InsertRefPlane opt, Abs(pos) * MM, 0, 0, 0, 0
            Set ft = model.FeatureByPositionReverse(0)
            If Abs(PlaneCoordinate(ft, w) - pos * MM) < 0.0000001 Then Exit For
            If tries = 2 Then                                       ' both directions tried: give up loudly
                LogFail "reference plane " & key & " is at the wrong place"
                Set PlaneAt = Nothing
                Exit Function
            End If
            ft.Select2 False, 0                                     ' wrong side: delete and flip
            model.EditDelete
            If opt = 8 Then opt = 8 + 256 Else opt = 8
        Next tries
        ft.Name = "P " & ax & " " & Trim(Str(Round(pos, 3)))
    End If
    nPlanes = nPlanes + 1
    ReDim Preserve planeKey(1 To nPlanes)
    ReDim Preserve planeFeat(1 To nPlanes)
    planeKey(nPlanes) = key
    Set planeFeat(nPlanes) = ft
    Set PlaneAt = ft
End Function

Private Function PlaneCoordinate(ft As Object, w As Long) As Double
    Dim v As Variant
    v = ft.GetSpecificFeature2.Transform.ArrayData                  ' 9, 10, 11 = x, y, z of the plane origin (m)
    If w = 1 Then PlaneCoordinate = v(11)
    If w = 2 Then PlaneCoordinate = v(10)
    If w = 3 Then PlaneCoordinate = v(9)
End Function

' Model point (mm) -> sketch coordinates (m), with the sketch's own transform: no assumption on its axes.
Private Sub ToSketch(sk As Object, ax As String, a As Double, b As Double, p As Double, u As Double, v As Double)
    Dim d(0 To 2) As Double, w As Variant, pt As Object
    If ax = "x" Then
        d(0) = p * MM: d(1) = a * MM: d(2) = b * MM
    ElseIf ax = "y" Then
        d(0) = a * MM: d(1) = p * MM: d(2) = b * MM
    Else
        d(0) = a * MM: d(1) = b * MM: d(2) = p * MM
    End If
    w = d
    Set pt = swApp.GetMathUtility.CreatePoint(w)
    Set pt = pt.MultiplyTransform(sk.ModelToSketchTransform)
    w = pt.ArrayData
    u = w(0): v = w(1)
End Sub

Private Sub DrawCircle(model As Object, sk As Object, ax As String, a As Double, b As Double, p As Double, radius As Double)
    Dim u As Double, v As Double
    ToSketch sk, ax, a, b, p, u, v
    model.SketchManager.CreateCircleByRadius u, v, 0, radius * MM
End Sub

Private Sub DrawLoop(model As Object, sk As Object, ax As String, p() As Double, n As Long, pos As Double)
    Dim i As Long, j As Long, u1 As Double, v1 As Double, u2 As Double, v2 As Double
    For i = 1 To n
        j = i + 1
        If j > n Then j = 1
        ToSketch sk, ax, p(2 * i - 1), p(2 * i), pos, u1, v1
        ToSketch sk, ax, p(2 * j - 1), p(2 * j), pos, u2, v2
        model.SketchManager.CreateLine u1, v1, 0, u2, v2, 0
    Next i
End Sub

' Constant-radius fillet on the edge nearest to a point. A missing fillet is a warning: it has no functional role.
Private Function BuildFillet(model As Object, ax As String, a As Double, b As Double, p As Double, radius As Double, title As String) As Boolean
    Dim x As Double, y As Double, z As Double, bodies As Variant, edges As Variant, i As Long, best As Long, d As Double, dBest As Double
    Dim c As Variant, ft As Object
    BuildFillet = True
    If ax = "x" Then
        x = p: y = a: z = b
    ElseIf ax = "y" Then
        x = a: y = p: z = b
    Else
        x = a: y = b: z = p
    End If
    bodies = model.GetBodies2(0, True)                              ' 0 = solid bodies
    edges = bodies(0).GetEdges
    dBest = 1: best = -1
    For i = LBound(edges) To UBound(edges)
        c = edges(i).GetClosestPointOn(x * MM, y * MM, z * MM)
        d = Sqr((c(0) - x * MM) ^ 2 + (c(1) - y * MM) ^ 2 + (c(2) - z * MM) ^ 2)
        If d < dBest Then
            dBest = d
            best = i
        End If
    Next i
    If best < 0 Or dBest > 0.00005 Then
        LogWarn title & ": no edge within 0.05 mm, fillet skipped"
        Exit Function
    End If
    model.ClearSelection2 True
    edges(best).Select4 False, Nothing
    Set ft = Nothing
    On Error Resume Next
    Set ft = model.FeatureManager.FeatureFillet3(195, radius * MM, radius * MM, 0, 0, 0, 0, Empty, Empty, Empty, Empty, Empty, Empty, Empty)
    If ft Is Nothing Then Set ft = model.FeatureManager.FeatureFillet(195, radius * MM, 0, 0, Empty, Empty, Empty)
    On Error GoTo 0
    If ft Is Nothing Then
        LogWarn title & ": fillet not created"
    Else
        ft.Name = title
    End If
End Function

' Compare the result with the CadQuery model: feature count, one body, volume, bounding box.
Private Sub CheckPart(model As Object, c() As String, done As Long)
    Dim b As Variant, m As Variant, g As Variant, i As Long, e As Double, v As Double
    b = model.GetBodies2(0, True)
    If IsEmpty(b) Then
        LogFail c(0) & ": no solid body"
        Exit Sub
    End If
    If UBound(b) <> LBound(b) Then LogFail c(0) & ": " & (UBound(b) - LBound(b) + 1) & " bodies instead of one"
    If done <> CLng(Val(c(11))) Then LogFail c(0) & ": " & done & " features of " & c(11)
    m = b(0).GetMassProperties(1)
    v = m(3) * 1000000000#                                          ' m3 -> mm3
    g = b(0).GetBodyBox
    For i = 0 To 5
        If Abs(g(i) / MM - Val(c(5 + i))) > e Then e = Abs(g(i) / MM - Val(c(5 + i)))
    Next i
    LogLine "volume " & Trim(Str(Round(v, 1))) & " mm3 (CadQuery " & c(4) & "), box error " & Trim(Str(Round(e, 3))) & " mm"
    If FileExists(DataDir() & "parameters_user.csv") Then
        LogLine "user parameters are active: the comparison with CadQuery is for information only"
    Else
        If Abs(v - Val(c(4))) > 0.005 * Val(c(4)) Then LogFail c(0) & ": volume differs by more than 0.5 %"
        If e > 0.1 Then LogFail c(0) & ": bounding box differs by more than 0.1 mm"
    End If
End Sub
