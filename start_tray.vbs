Set WshShell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
ScriptDir = fso.GetParentFolderName(WScript.ScriptFullName)

PythonwPath = ScriptDir & "\.venv\Scripts\pythonw.exe"
ScriptPath = ScriptDir & "\smart_lamp_controller\main_tray.py"

If Not fso.FileExists(PythonwPath) Then
    MsgBox "Ambiente virtual nao encontrado!" & vbCrLf & "Execute setup_venv.bat primeiro.", vbCritical, "Smart Lamp Controller"
    WScript.Quit 1
End If

WshShell.CurrentDirectory = ScriptDir
WshShell.Run """" & PythonwPath & """ """ & ScriptPath & """", 0, False
