' 221 local test client (no console). API on 127.0.0.1:8000
Option Explicit

Dim fso, sh, scriptDir, exe

Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
exe = scriptDir & "\LookSearch\LookSearch.exe"

If Not fso.FileExists(exe) Then
  MsgBox "LookSearch.exe not found:" & vbCrLf & vbCrLf & exe, vbCritical, "LookSearch"
  WScript.Quit 1
End If

sh.Environment("PROCESS")("LOOK_API_BASE") = "http://127.0.0.1:8000"
sh.CurrentDirectory = scriptDir & "\LookSearch"
sh.Run """" & exe & """", 1, False
