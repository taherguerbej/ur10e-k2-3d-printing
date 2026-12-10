Attribute VB_Name = "UpdateParameters"
Option Explicit
' MACRO 3. Changes dimensions of our own parts inside SOLIDWORKS and rebuilds them.
' Run: Main_UpdateParameters. Enter lines such as   motor_ear_pitch = 44.6   (mm); an empty entry starts the rebuild.
' The values are kept in data\parameters_user.csv. Delete that file to return to the project values.
'
' LIMIT: our own parts follow every parameter. The models of the purchased components and the placement table are computed
' by the Python scripts. For a parameter marked 'moves_components = yes' in parameters.csv the macro gives a warning: enter
' the same value in parameters\dimensions.yaml, run scripts\regenerate_all.sh, then run macros 1 and 2 on the new files.

Public Sub Main_UpdateParameters()
    Dim s As String, i As Long
    If Not InitK2("UpdateParameters") Then Exit Sub
    LoadParameters
    Do
        s = InputBox("parameter = value in mm (empty: rebuild the parts)", "K2 toolhead parameters")
        If Trim(s) = "" Then Exit Do
        i = InStr(s, "=")
        If i > 1 Then StoreValue Trim(Left(s, i - 1)), Trim(Mid(s, i + 1))
    Loop
    RebuildAll
    Finish "Update parameters"
End Sub

' Add one value to parameters_user.csv. A later line replaces an earlier one with the same name.
Public Sub StoreValue(n As String, v As String)
    Dim f As Integer, isNew As Boolean, w As String
    w = Replace(v, ",", ".")
    If Not HasPar(n) Then
        LogFail "unknown parameter " & n
        Exit Sub
    End If
    If w = "" Or InStr("+-.0123456789", Left(w, 1)) = 0 Then
        LogFail n & ": '" & v & "' is not a number"
        Exit Sub
    End If
    If MovesComponents(n) Then LogWarn n & " also changes purchased-component models or placements: set it in dimensions.yaml and regenerate before macro 2"
    isNew = Not FileExists(DataDir() & "parameters_user.csv")
    f = FreeFile
    Open DataDir() & "parameters_user.csv" For Append As #f
    If isNew Then Print #f, "name,value"
    Print #f, n & "," & w
    Close #f
    LogLine n & " = " & w & " mm (was " & Trim(Str(Par(n))) & ")"
End Sub

' Rebuild without questions, from parameters.csv and parameters_user.csv.
Public Sub RebuildAll()
    LoadParameters
    If LocalSave Then swApp.CloseAllDocuments True          ' otherwise unsaved parts would be lost
    BuildAllParts
End Sub

Public Function MovesComponents(n As String) As Boolean
    Dim L() As String, k As Long, i As Long, c() As String
    MovesComponents = False
    k = ReadLines(DataDir() & "parameters.csv", L)
    For i = 2 To k
        c = Split(L(i), ",")
        If c(0) = n And c(4) = "yes" Then MovesComponents = True
    Next i
End Function
