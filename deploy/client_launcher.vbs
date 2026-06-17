' Hospital client launcher (no console). Same folder as LookSearch\ and client_launcher.bat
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

sh.Environment("PROCESS")("LOOK_API_BASE") = "http://192.168.100.221:8000"
' Sync api_base.txt for direct LookSearch.exe launch (new client builds)
Dim apiFile
apiFile = scriptDir & "\api_base.txt"
On Error Resume Next
Dim f
Set f = fso.CreateTextFile(apiFile, True)
f.WriteLine "http://192.168.100.221:8000"
f.Close
On Error GoTo 0
sh.CurrentDirectory = scriptDir & "\LookSearch"
sh.Run """" & exe & """", 1, False
