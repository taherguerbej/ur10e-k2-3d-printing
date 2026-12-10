Attribute VB_Name = "K2Common"
Option Explicit
' K2 toolhead on UR10e - shared code of the four macros. Import this module together with the others.
' Late binding only (no SOLIDWORKS type library reference), so that the same source can be tried in SOLIDWORKS Desktop and
' in SOLIDWORKS Connected of different releases. NOT YET RUN IN SOLIDWORKS: see README.md, "What has been tested".
'
' UNITS: every file of this project is in millimetres and degrees. The SOLIDWORKS API expects metres and radians.
'        All conversions go through MM (one place to check).

Public Const MM As Double = 0.001

Public swApp As Object
Public ProjectDir As String         ' folder that contains solidworks\ and cad\, with a trailing backslash
Public OutDir As String             ' local folder for the native files, with a trailing backslash
Public Sep As String                ' path separator
Public PartTemplate As String
Public AssemblyTemplate As String
Public FullyDefine As Boolean
Public LocalSave As Boolean        ' False: this installation does not let a macro save to the disk
Public nWarn As Long
Public nFail As Long

Private LogFile As String
Private pName(1 To 400) As String   ' parameter table
Private pVal(1 To 400) As Double
Private nPar As Long
Private ePos As Long                ' expression parser state
Private eTxt As String

' ------------------------------------------------------------------ start, configuration, log
Public Function InitK2(logName As String) As Boolean
    Dim f As Integer, s As String, i As Long, k As String, v As String, here As String
    InitK2 = False
    nWarn = 0: nFail = 0: nPar = 0
    Sep = "\"
    Set swApp = HostApplication()
    here = MacroFolder()
    ProjectDir = "": OutDir = "": PartTemplate = "": AssemblyTemplate = "": FullyDefine = False
    If FileExists(here & "config.ini") Then
        f = FreeFile
        Open here & "config.ini" For Input As #f
        Do While Not EOF(f)
            Line Input #f, s
            s = Trim(s)
            i = InStr(s, "=")
            If i > 1 And Left(s, 1) <> "#" Then
                k = LCase(Trim(Left(s, i - 1))): v = Trim(Mid(s, i + 1))
                If k = "project_dir" Then ProjectDir = v
                If k = "output_dir" Then OutDir = v
                If k = "part_template" Then PartTemplate = v
                If k = "assembly_template" Then AssemblyTemplate = v
                If k = "fully_define_sketches" Then FullyDefine = (v = "1")
            End If
        Loop
        Close #f
    End If
    If ProjectDir = "" Then ProjectDir = ParentFolder(here)
    If Not FileExists(WithSep(ProjectDir) & "solidworks" & Sep & "data" & Sep & "features.csv") Then
        ProjectDir = InputBox("Folder of the mechanical_design project (it contains cad and solidworks):", "K2 toolhead")
    End If
    ProjectDir = WithSep(ProjectDir)
    If Not FileExists(DataDir() & "features.csv") Then
        MsgBox "features.csv was not found in " & DataDir() & ". Set project_dir in solidworks" & Sep & "config.ini."
        Exit Function
    End If
    If OutDir = "" Then OutDir = ProjectDir & "solidworks" & Sep & "output"
    OutDir = WithSep(OutDir)
    MakeFolder OutDir
    LogFile = OutDir & logName & ".log"
    f = FreeFile
    Open LogFile For Output As #f
    Print #f, "K2 toolhead - " & logName & " - " & Format(Now, "yyyy-mm-dd hh:nn:ss")
    Close #f
    LogLine "Project: " & ProjectDir
    LogLine "SOLIDWORKS revision: " & swApp.RevisionNumber
    If PartTemplate = "" Then PartTemplate = swApp.GetUserPreferenceStringValue(8)          ' swDefaultTemplatePart
    If AssemblyTemplate = "" Then AssemblyTemplate = swApp.GetUserPreferenceStringValue(9)  ' swDefaultTemplateAssembly
    LogLine "Part template: " & PartTemplate
    LogLine "Assembly template: " & AssemblyTemplate
    LocalSave = SaveTest()
    InitK2 = True
End Function

' SOLIDWORKS connected to the 3DEXPERIENCE platform may refuse local files from the API (API help 2026, "SOLIDWORKS
' Connected"). Try with an empty part before anything is built.
Private Function SaveTest() As Boolean
    Dim model As Object, f As Long
    SaveTest = False
    f = nFail
    Set model = swApp.NewDocument(PartTemplate, 0, 0, 0)
    If model Is Nothing Then Exit Function                  ' reported later, with the template name
    SaveTest = SaveLocal(model, OutDir & "save_test.SLDPRT")
    swApp.CloseDoc model.GetTitle
    nFail = f
    If SaveTest Then
        LogLine "Local saving: works"
    Else
        LogWarn "Local saving: refused by this installation. See README.md, 'SOLIDWORKS connected to 3DEXPERIENCE'"
    End If
End Function

Public Function DataDir() As String
    DataDir = ProjectDir & "solidworks" & Sep & "data" & Sep
End Function

Public Sub LogLine(s As String)
    Dim f As Integer
    f = FreeFile
    Open LogFile For Append As #f
    Print #f, s
    Close #f
End Sub

Public Sub LogWarn(s As String)
    nWarn = nWarn + 1
    LogLine "WARNING  " & s
End Sub

Public Sub LogFail(s As String)
    nFail = nFail + 1
    LogLine "FAILED   " & s
End Sub

Public Sub Finish(what As String)
    LogLine what & ": " & nFail & " failure(s), " & nWarn & " warning(s)"
    Notify what & vbCrLf & nFail & " failure(s), " & nWarn & " warning(s)" & vbCrLf & "Log: " & LogFile
End Sub

' ------------------------------------------------------------------ files
Public Function WithSep(p As String) As String
    If Right(p, 1) = Sep Then WithSep = p Else WithSep = p & Sep
End Function

Public Function ParentFolder(p As String) As String
    Dim q As String, i As Long
    q = p
    If Right(q, 1) = Sep Then q = Left(q, Len(q) - 1)
    ParentFolder = q
    For i = Len(q) To 1 Step -1
        If Mid(q, i, 1) = Sep Then
            ParentFolder = Left(q, i)
            Exit Function
        End If
    Next i
End Function

Public Function FileExists(p As String) As Boolean
    FileExists = (Len(Dir(p)) > 0)
End Function

Public Sub MakeFolder(p As String)
    Dim q As String
    q = p
    If Right(q, 1) = Sep Then q = Left(q, Len(q) - 1)
    If Len(Dir(q, 16)) = 0 Then MkDir q                     ' 16 = vbDirectory
End Sub

' Read a CSV written by generate_*.py: comma separated, no quotes inside the fields that the macros use, dot decimals.
Public Function ReadLines(path As String, lines() As String) As Long
    Dim f As Integer, s As String, n As Long
    f = FreeFile
    Open path For Input As #f
    Do While Not EOF(f)
        Line Input #f, s
        If Right(s, 1) = vbCr Then s = Left(s, Len(s) - 1)
        If Len(Trim(s)) > 0 Then
            n = n + 1
            ReDim Preserve lines(1 To n)
            lines(n) = s
        End If
    Loop
    Close #f
    ReadLines = n
End Function

' ------------------------------------------------------------------ parameters and expressions
Public Sub SetPar(n As String, v As Double)
    Dim i As Long
    For i = 1 To nPar
        If pName(i) = n Then
            pVal(i) = v
            Exit Sub
        End If
    Next i
    nPar = nPar + 1
    pName(nPar) = n
    pVal(nPar) = v
End Sub

Public Function HasPar(n As String) As Boolean
    Dim i As Long
    HasPar = False
    For i = 1 To nPar
        If pName(i) = n Then HasPar = True
    Next i
End Function

Public Function Par(n As String) As Double
    Dim i As Long
    For i = 1 To nPar
        If pName(i) = n Then
            Par = pVal(i)
            Exit Function
        End If
    Next i
    LogFail "unknown parameter '" & n & "' in expression '" & eTxt & "'"
    Par = 0
End Function

' parameters.csv, then the user's overrides, then derived.csv in order.
Public Sub LoadParameters()
    Dim L() As String, n As Long, i As Long, c() As String
    nPar = 0
    n = ReadLines(DataDir() & "parameters.csv", L)
    For i = 2 To n
        c = Split(L(i), ",")
        SetPar c(0), Val(c(1))                              ' Val always reads a dot, whatever the Windows locale
    Next i
    If FileExists(DataDir() & "parameters_user.csv") Then
        n = ReadLines(DataDir() & "parameters_user.csv", L)
        For i = 2 To n
            c = Split(L(i), ",")
            If HasPar(c(0)) Then
                SetPar c(0), Val(c(1))
                LogLine "User value: " & c(0) & " = " & c(1) & " mm"
            Else
                LogFail "parameters_user.csv: unknown parameter " & c(0)
            End If
        Next i
    End If
    n = ReadLines(DataDir() & "derived.csv", L)
    For i = 2 To n
        c = Split(L(i), ",")
        SetPar c(0), Ev(c(1))
    Next i
End Sub

' Arithmetic evaluator: + - * / ( ) names, COSD SIND SQRT (degrees). MIN and MAX are not used by the tables.
Public Function Ev(s As String) As Double
    eTxt = Replace(s, " ", "")
    ePos = 1
    Ev = EvSum()
    If ePos <= Len(eTxt) Then LogFail "cannot read expression '" & s & "'"
End Function

Private Function EvSum() As Double
    Dim a As Double, c As String
    a = EvProd()
    Do While ePos <= Len(eTxt)
        c = Mid(eTxt, ePos, 1)
        If c = "+" Then
            ePos = ePos + 1
            a = a + EvProd()
        ElseIf c = "-" Then
            ePos = ePos + 1
            a = a - EvProd()
        Else
            Exit Do
        End If
    Loop
    EvSum = a
End Function

Private Function EvProd() As Double
    Dim a As Double, c As String
    a = EvAtom()
    Do While ePos <= Len(eTxt)
        c = Mid(eTxt, ePos, 1)
        If c = "*" Then
            ePos = ePos + 1
            a = a * EvAtom()
        ElseIf c = "/" Then
            ePos = ePos + 1
            a = a / EvAtom()
        Else
            Exit Do
        End If
    Loop
    EvProd = a
End Function

Private Function EvAtom() As Double
    Dim c As String, w As String, v As Double
    c = Mid(eTxt, ePos, 1)
    If c = "-" Then
        ePos = ePos + 1
        EvAtom = -EvAtom()
        Exit Function
    End If
    If c = "(" Then
        ePos = ePos + 1
        v = EvSum()
        ePos = ePos + 1                                     ' closing parenthesis
        EvAtom = v
        Exit Function
    End If
    w = ""
    Do While ePos <= Len(eTxt)
        c = Mid(eTxt, ePos, 1)
        If InStr("+-*/()", c) > 0 Then Exit Do
        w = w & c
        ePos = ePos + 1
    Loop
    If InStr("0123456789.", Left(w, 1)) > 0 Then
        EvAtom = Val(w)
    ElseIf w = "COSD" Or w = "SIND" Or w = "SQRT" Then
        ePos = ePos + 1
        v = EvSum()
        ePos = ePos + 1
        If w = "COSD" Then EvAtom = Cos(v * Atn(1) / 45)
        If w = "SIND" Then EvAtom = Sin(v * Atn(1) / 45)
        If w = "SQRT" Then EvAtom = Sqr(v)
    Else
        EvAtom = Par(w)
    End If
End Function

' ------------------------------------------------------------------ SOLIDWORKS helpers
' The three default planes, found by type and order: their names depend on the language of SOLIDWORKS.
' 1 = XY (Front, normal z), 2 = XZ (Top, normal y), 3 = YZ (Right, normal x)
Public Function DefaultPlane(owner As Object, which As Long) As Object
    Dim ft As Object, n As Long
    Set ft = owner.FirstFeature
    Do While Not ft Is Nothing
        If ft.GetTypeName2 = "RefPlane" Then
            n = n + 1
            If n = which Then
                Set DefaultPlane = ft
                Exit Function
            End If
        End If
        Set ft = ft.GetNextFeature
    Loop
    Set DefaultPlane = Nothing
End Function

Public Sub AddText(model As Object, n As String, v As String)
    model.Extension.CustomPropertyManager("").Add3 n, 30, v, 1      ' 30 = text, 1 = replace value
End Sub
