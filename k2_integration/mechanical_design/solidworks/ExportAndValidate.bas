Attribute VB_Name = "ExportAndValidate"
Option Explicit
' MACRO 4. Opens every generated part and assembly, rebuilds it, looks for errors and exports STEP files.
' Run: Main_ExportAndValidate. Result: output\step\*.step and output\ExportAndValidate.log
' The STEP version (AP203, AP214, AP242) is the one selected in SOLIDWORKS: System Options > Export > STEP.

Public Sub Main_ExportAndValidate()
    Dim nFiles As Long
    If Not InitK2("ExportAndValidate") Then Exit Sub
    If Not LocalSave Then
        LogFail "This macro needs local files"
        Finish "Export and validate"
        Exit Sub
    End If
    MakeFolder OutDir & "step"
    nFiles = CheckFolder(OutDir & "parts" & Sep, ".SLDPRT")
    If nFiles < CountLines(DataDir() & "parts.csv") Then LogFail "only " & nFiles & " custom parts found"
    nFiles = CheckFolder(OutDir & "assemblies" & Sep, ".SLDASM")
    If nFiles = 0 Then LogFail "no assembly found"
    Finish "Export and validate"
End Sub

Private Function CountLines(p As String) As Long
    Dim L() As String
    CountLines = ReadLines(p, L) - 1
End Function

Private Function CheckFolder(folder As String, ext As String) As Long
    Dim names() As String, n As Long, i As Long, s As String
    s = Dir(folder & "*" & ext)                                     ' list first: Dir must not be nested
    Do While s <> ""
        If Left(s, 2) <> "~$" Then
            n = n + 1
            ReDim Preserve names(1 To n)
            names(n) = s
        End If
        s = Dir()
    Loop
    For i = 1 To n
        CheckOne folder & names(i), Left(names(i), Len(names(i)) - Len(ext))
    Next i
    CheckFolder = n
End Function

Private Sub CheckOne(path As String, title As String)
    Dim model As Object, ok As Boolean, out As String
    Set model = OpenNative(path)
    If model Is Nothing Then Exit Sub
    ok = model.ForceRebuild3(False)
    If Not ok Then LogFail title & ": rebuild reported an error"
    CheckFeatures model, title
    If model.GetType = 2 Then CheckComponents model, title
    If InStr(title, "__") = 0 Then                                  ' sub-assemblies are contained in the main files
        out = OutDir & "step" & Sep & title & ".step"
        If SaveLocal(model, out) Then LogLine title & ": checked and exported"
    End If
    swApp.CloseAllDocuments True
End Sub

Private Sub CheckFeatures(model As Object, title As String)
    Dim ft As Object, isWarning As Boolean, e As Long
    Set ft = model.FirstFeature
    Do While Not ft Is Nothing
        isWarning = False
        e = ft.GetErrorCode2(isWarning)
        If e <> 0 Then
            If isWarning Then
                LogWarn title & " / " & ft.Name & ": code " & e
            Else
                LogFail title & " / " & ft.Name & ": error " & e
            End If
        End If
        Set ft = ft.GetNextFeature
    Loop
End Sub

Private Sub CheckComponents(model As Object, title As String)
    Dim v As Variant, i As Long, n As Long, p As String
    v = model.GetComponents(False)                                  ' all levels
    If IsEmpty(v) Then
        LogFail title & ": empty assembly"
        Exit Sub
    End If
    For i = LBound(v) To UBound(v)
        p = v(i).GetPathName
        If Not FileExists(p) Then
            LogFail title & ": unresolved reference " & p
        ElseIf v(i).IsSuppressed Then
            LogFail title & ": suppressed component " & v(i).Name2
        Else
            n = n + 1
        End If
    Next i
    LogLine title & ": " & n & " components resolved"
End Sub
