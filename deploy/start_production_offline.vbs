' Start API in background (no console window). Run on 221 only.
Option Explicit

Dim fso, sh, scriptDir, root, envFile, exe, backend, wmi, procs

Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
root = fso.GetParentFolderName(scriptDir)
envFile = root & "\backend\.env"
exe = root & "\deploy\offline_bundle\api_dist\LookSearchAPI\LookSearchAPI.exe"
backend = root & "\backend"

If Not fso.FileExists(envFile) Then
  MsgBox "Missing backend\.env" & vbCrLf & vbCrLf & "Copy deploy\env.production.example to backend\.env", vbCritical, "LookSearch API"
  WScript.Quit 1
End If

If Not fso.FileExists(exe) Then
  MsgBox "LookSearchAPI.exe not found:" & vbCrLf & vbCrLf & exe, vbCritical, "LookSearch API"
  WScript.Quit 1
End If

Set wmi = GetObject("winmgmts:")
Set procs = wmi.ExecQuery("SELECT * FROM Win32_Process WHERE Name='LookSearchAPI.exe'")
If procs.Count > 0 Then
  MsgBox "API is already running (LookSearchAPI.exe)." & vbCrLf & "Stop: deploy\stop_api.bat", vbInformation, "LookSearch API"
  WScript.Quit 0
End If

sh.CurrentDirectory = backend
sh.Run """" & exe & """", 0, False
MsgBox "API started in background." & vbCrLf & vbCrLf & "Log: backend\logs\api.log" & vbCrLf & "Debug: deploy\start_production_offline.bat", vbInformation, "LookSearch API"
