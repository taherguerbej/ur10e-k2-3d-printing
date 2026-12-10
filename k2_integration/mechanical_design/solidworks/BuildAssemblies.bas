Attribute VB_Name = "BuildAssemblies"
Option Explicit
' MACRO 2. Converts the component STEP files to native documents, then builds the toolhead and the three robot mountings
' from data\placements.csv (position in mm, rotation matrix in rows).
' Run after Main_GenerateParts: Main_BuildAssemblies. Result: output\assemblies\*.SLDASM and output\BuildAssemblies.log
'
' Placement: each component gets its exact transformation. A component whose frame coincides with the assembly frame is
' then located by three coincident mates between default planes; any other component is fixed. Functional mates (screw in
' hole, face on face) are NOT created: the interfaces are not measured yet.

Private done() As String
Private doneAs() As String
Private nDone As Long

Public Sub Main_BuildAssemblies()
    Dim L() As String, n As Long, i As Long, c() As String, current As String
    If Not InitK2("BuildAssemblies") Then Exit Sub
    If Not LocalSave Then
        LogFail "This macro needs local files. Import cad\assemblies\*.step instead"
        Finish "Build assemblies"
        Exit Sub
    End If
    MakeFolder OutDir & "components"
    MakeFolder OutDir & "assemblies"
    nDone = 0
    n = ReadLines(DataDir() & "placements.csv", L)
    current = ""
    For i = 2 To n
        c = Split(L(i), ",")
        If c(0) <> current Then
            current = c(0)
            BuildOne current, L, n
        End If
    Next i
    Finish "Build assemblies"
End Sub

' One assembly = one sub-assembly per group (Structure, Extrusion_system, ...), all expressed in the frame of the assembly.
Private Sub BuildOne(asmName As String, L() As String, n As Long)
    Dim i As Long, j As Long, c() As String, groups() As String, g As Long, seen As Boolean, root As Object, p As String, cmp As Object
    LogLine "=== " & asmName
    For i = 2 To n
        c = Split(L(i), ",")
        If c(0) = asmName Then
            seen = False
            For j = 1 To g
                If groups(j) = c(16) Then seen = True
            Next j
            If Not seen Then
                g = g + 1
                ReDim Preserve groups(1 To g)
                groups(g) = c(16)
                BuildGroup asmName, c(16), L, n
            End If
        End If
    Next i
    Set root = swApp.NewDocument(AssemblyTemplate, 0, 0, 0)
    If root Is Nothing Then
        LogFail asmName & ": no new assembly. Check assembly_template in config.ini"
        Exit Sub
    End If
    AddText root, "Status", "CONCEPT - reconstructed K2 geometry, not measured, not for manufacture"
    For j = 1 To g
        p = GroupFile(asmName, groups(j))
        If FileExists(p) Then
            Set cmp = Insert(root, p)
            If Not cmp Is Nothing Then MatePlanes root, cmp, groups(j)
        Else
            LogFail asmName & ": missing sub-assembly " & groups(j)
        End If
    Next j
    root.ForceRebuild3 False
    SaveLocal root, OutDir & "assemblies" & Sep & asmName & ".SLDASM"
    swApp.CloseAllDocuments True
End Sub

Private Function GroupFile(asmName As String, g As String) As String
    GroupFile = OutDir & "assemblies" & Sep & asmName & "__" & g & ".SLDASM"
End Function

Private Sub BuildGroup(asmName As String, g As String, L() As String, n As Long)
    Dim model As Object, i As Long, c() As String, f As String, cmp As Object, want As Long, got As Long
    Set model = swApp.NewDocument(AssemblyTemplate, 0, 0, 0)
    If model Is Nothing Then
        LogFail g & ": no new assembly"
        Exit Sub
    End If
    For i = 2 To n
        c = Split(L(i), ",")
        If c(0) = asmName And c(16) = g Then
            want = want + 1
            f = NativeFile(c(2), c(1))
            If f <> "" Then
                swApp.ActivateDoc3 model.GetTitle, False, 0, 0
                Set cmp = Insert(model, f)
                If Not cmp Is Nothing Then
                    got = got + 1
                    PlaceComponent model, cmp, c
                End If
            End If
        End If
    Next i
    LogLine g & ": " & got & " of " & want & " components"
    If got <> want Then LogFail asmName & " / " & g & ": missing components"
    model.ForceRebuild3 False
    SaveLocal model, GroupFile(asmName, g)
    swApp.CloseDoc model.GetTitle
End Sub

' Native file of a component: our own part, or the STEP file converted once.
Private Function NativeFile(folder As String, comp As String) As String
    Dim i As Long, src As String, dst As String, model As Object, e As Long, ext As String
    NativeFile = ""
    If folder = "custom_brackets" Then
        NativeFile = OutDir & "parts" & Sep & comp & ".SLDPRT"
        If Not FileExists(NativeFile) Then
            LogFail "missing " & comp & ".SLDPRT: run Main_GenerateParts first"
            NativeFile = ""
        End If
        Exit Function
    End If
    For i = 1 To nDone
        If done(i) = comp Then
            NativeFile = doneAs(i)
            Exit Function
        End If
    Next i
    If folder = "assembly_specific" Then
        src = ProjectDir & "cad" & Sep & "assemblies" & Sep & folder & Sep & comp & ".step"
    Else
        src = ProjectDir & "cad" & Sep & folder & Sep & comp & ".step"
    End If
    If Not FileExists(src) Then
        LogFail "missing STEP file " & src
        Exit Function
    End If
    Set model = swApp.LoadFile4(src, "r", Nothing, e)
    If model Is Nothing Then
        LogFail "STEP import " & comp & " (error " & e & ")"
        Exit Function
    End If
    ext = ".SLDPRT"
    If model.GetType = 2 Then ext = ".SLDASM"                       ' a file with several solids may open as an assembly
    dst = OutDir & "components" & Sep & comp & ext
    If SaveLocal(model, dst) Then
        nDone = nDone + 1
        ReDim Preserve done(1 To nDone)
        ReDim Preserve doneAs(1 To nDone)
        done(nDone) = comp
        doneAs(nDone) = dst
        NativeFile = dst
    End If
    swApp.CloseDoc model.GetTitle
End Function

Private Function Insert(asm As Object, path As String) As Object
    Dim cmp As Object
    If OpenNative(path) Is Nothing Then
        Set Insert = Nothing
        Exit Function
    End If
    swApp.ActivateDoc3 asm.GetTitle, False, 0, 0
    Set cmp = asm.AddComponent5(path, 0, "", False, "", 0, 0, 0)
    If cmp Is Nothing Then LogFail "insert " & path
    Set Insert = cmp
End Function

' MathTransform array: elements 0-8 are the images of the x, y and z axes (the COLUMNS of the usual matrix),
' 9-11 the translation in metres, 12 the scale.
Private Sub PlaceComponent(asm As Object, cmp As Object, c() As String)
    Dim a(0 To 15) As Double, w As Variant, i As Long, j As Long, t As Object, same As Boolean
    same = True
    For i = 0 To 2
        For j = 0 To 2
            a(3 * j + i) = Val(c(7 + 3 * i + j))                    ' column j of the matrix -> row j of the array
            If i = j And Abs(a(3 * j + i) - 1) > 0.0000001 Then same = False
            If i <> j And Abs(a(3 * j + i)) > 0.0000001 Then same = False
        Next j
        a(9 + i) = Val(c(4 + i)) * MM
        If Abs(a(9 + i)) > 0.000000001 Then same = False
    Next i
    a(12) = 1
    w = a
    Set t = swApp.GetMathUtility.CreateTransform(w)
    asm.ClearSelection2 True
    cmp.Select4 False, Nothing, False
    asm.UnfixComponent
    cmp.Transform2 = t
    If same Then
        MatePlanes asm, cmp, c(1)
    Else
        asm.ClearSelection2 True
        cmp.Select4 False, Nothing, False
        asm.FixComponent
    End If
End Sub

' Three coincident mates between the default planes of the component and of the assembly. Falls back to Fix.
Private Sub MatePlanes(asm As Object, cmp As Object, title As String)
    Dim k As Long, a As Object, b As Object, e As Long, m As Object, ok As Boolean
    ok = True
    asm.ClearSelection2 True
    cmp.Select4 False, Nothing, False
    asm.UnfixComponent
    For k = 1 To 3
        Set a = DefaultPlane(asm, k)
        Set b = DefaultPlane(cmp, k)
        If a Is Nothing Or b Is Nothing Then
            ok = False
        Else
            asm.ClearSelection2 True
            a.Select2 False, 1
            b.Select2 True, 1
            Set m = Nothing
            On Error Resume Next
            Set m = asm.AddMate5(0, 0, False, 0, 0, 0, 1, 1, 0, 0, 0, False, False, 0, e)      ' 0 = coincident, 0 = aligned
            On Error GoTo 0
            If m Is Nothing Then ok = False
        End If
    Next k
    asm.ClearSelection2 True
    If Not ok Then
        LogWarn title & ": plane mates not created, component fixed instead"
        cmp.Select4 False, Nothing, False
        asm.FixComponent
        asm.ClearSelection2 True
    End If
End Sub
