' OnlyMage System Tray Silent Launcher (Zero CMD window, Low RAM Idle!)
' Opens System Tray + Lightweight Local Server + Browser (after health ready).

Option Explicit

Dim fso, shell, env, rootDir, pywPath, startBat, backendDir
Dim i, arg, port, openBrowser, delaySec, cmd, fullArgs

Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

rootDir = fso.GetParentFolderName(fso.GetParentFolderName(WScript.ScriptFullName))
backendDir = fso.BuildPath(rootDir, "backend")
pywPath = fso.BuildPath(rootDir, ".venv\Scripts\pythonw.exe")
If Not fso.FileExists(pywPath) Then
    ' Support portable/embeddable Python bundle layout: .\python\pythonw.exe
    pywPath = fso.BuildPath(rootDir, "python\pythonw.exe")
End If
startBat = fso.BuildPath(rootDir, "scripts\start.bat")

port = "8000"
openBrowser = False
delaySec = 0

For i = 0 To WScript.Arguments.Count - 1
    arg = WScript.Arguments(i)
    If LCase(arg) = "--open-browser" Then
        openBrowser = True
    ElseIf LCase(arg) = "--port" And i + 1 < WScript.Arguments.Count Then
        port = WScript.Arguments(i + 1)
    ElseIf LCase(arg) = "--delay" And i + 1 < WScript.Arguments.Count Then
        delaySec = CLng(WScript.Arguments(i + 1))
    End If
Next

If delaySec > 0 Then
    WScript.Sleep delaySec * 1000
End If

' Anti-freeze Windows thread caps before Python loads any library
Set env = shell.Environment("PROCESS")
env("OMP_NUM_THREADS") = "2"
env("OPENBLAS_NUM_THREADS") = "2"
env("MKL_NUM_THREADS") = "2"
env("NUMEXPR_NUM_THREADS") = "2"
env("OMP_WAIT_POLICY") = "PASSIVE"
If env("ONLYMAGE_THREADS") = "" Then env("ONLYMAGE_THREADS") = "2"

If fso.FileExists(pywPath) Then
    fullArgs = "-m app.cli tray --host 127.0.0.1 --port " & port
    If openBrowser Then
        fullArgs = fullArgs & " --open-browser"
    End If
    shell.CurrentDirectory = backendDir
    cmd = """" & pywPath & """ " & fullArgs
    ' Window style 0 = completely hidden (no black CMD flash)
    shell.Run cmd, 0, False
ElseIf openBrowser And fso.FileExists(startBat) Then
    shell.CurrentDirectory = rootDir
    shell.Run """" & startBat & """ " & port, 1, False
End If
