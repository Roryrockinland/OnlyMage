' OnlyMage Silent Background Launcher (Zero CMD window!)
' Usage:
'   wscript.exe //B //NoLogo scripts\start_silent.vbs --port 8000
'   wscript.exe //B //NoLogo scripts\start_silent.vbs --port 8000 --open-browser

Option Explicit

Dim fso, shell, env, rootDir, pywPath, startBat, backendDir
Dim i, arg, port, openBrowser, cmd, fullArgs

Set fso = CreateObject("Scripting.FileSystemObject")
Set shell = CreateObject("WScript.Shell")

rootDir = fso.GetParentFolderName(fso.GetParentFolderName(WScript.ScriptFullName))
backendDir = fso.BuildPath(rootDir, "backend")
pywPath = fso.BuildPath(rootDir, ".venv\Scripts\pythonw.exe")
startBat = fso.BuildPath(rootDir, "scripts\start.bat")

port = "8000"
openBrowser = False

For i = 0 To WScript.Arguments.Count - 1
    arg = WScript.Arguments(i)
    If LCase(arg) = "--open-browser" Then
        openBrowser = True
    ElseIf LCase(arg) = "--port" And i + 1 < WScript.Arguments.Count Then
        port = WScript.Arguments(i + 1)
    End If
Next

' Windows anti-freeze guards
Set env = shell.Environment("PROCESS")
env("OMP_NUM_THREADS") = "2"
env("OPENBLAS_NUM_THREADS") = "2"
env("MKL_NUM_THREADS") = "2"
env("NUMEXPR_NUM_THREADS") = "2"
env("OMP_WAIT_POLICY") = "PASSIVE"
If env("ONLYMAGE_THREADS") = "" Then env("ONLYMAGE_THREADS") = "2"

If fso.FileExists(pywPath) Then
    fullArgs = "-m app.cli serve --host 127.0.0.1 --port " & port & " --auto-port --silent"
    If openBrowser Then
        fullArgs = fullArgs & " --open-browser"
    End If
    shell.CurrentDirectory = backendDir
    cmd = """" & pywPath & """ " & fullArgs
    ' Window style 0 = completely hidden, False = do not block login/caller
    shell.Run cmd, 0, False
Else
    ' If .venv is not yet installed, run start.bat only when user explicitly asked to open browser
    If openBrowser And fso.FileExists(startBat) Then
        shell.CurrentDirectory = rootDir
        shell.Run """" & startBat & """ " & port, 1, False
    End If
End If
