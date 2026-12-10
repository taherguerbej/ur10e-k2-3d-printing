Attribute VB_Name = "K2Platform"
Option Explicit
' Everything that depends on the host (SOLIDWORKS Desktop or SOLIDWORKS Connected) is in this module.
' The macros only write LOCAL files. Saving to the 3DEXPERIENCE platform is a separate, manual step (README.md).
' K2Common tests local saving at the start, because a connected installation may refuse it. If yours needs another call,
' change SaveLocal here: nothing else has to be touched.

Public Function HostApplication() As Object
    Set HostApplication = Application.SldWorks
End Function

' Folder of the running macro. If it cannot be read, the user is asked for the project folder.
Public Function MacroFolder() As String
    Dim p As String
    p = ""
    On Error Resume Next
    p = HostApplication().GetCurrentMacroPathName
    On Error GoTo 0
    If p = "" Then MacroFolder = "" Else MacroFolder = ParentFolder(p)
End Function

Public Function SaveLocal(model As Object, path As String) As Boolean
    Dim e As Long, w As Long, ok As Boolean
    ok = model.Extension.SaveAs(path, 0, 1, Nothing, e, w)          ' 0 = current version, 1 = silent
    SaveLocal = ok And FileExists(path)
    If Not SaveLocal Then LogFail "save " & path & " (error " & e & ", warning " & w & ")"
End Function

Public Function OpenNative(path As String) As Object
    Dim e As Long, w As Long, t As Long
    t = 1                                                           ' swDocPART
    If UCase(Right(path, 6)) = "SLDASM" Then t = 2                  ' swDocASSEMBLY
    Set OpenNative = swApp.OpenDoc6(path, t, 1, "", e, w)
    If OpenNative Is Nothing Then LogFail "open " & path & " (error " & e & ")"
End Function

Public Sub Notify(s As String)
    MsgBox s
End Sub
