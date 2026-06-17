' Create desktop shortcut for hospital client (run once per PC after copying files)
Option Explicit

Dim fso, sh, scriptDir, exe, launcher, desktop, shortcutPath, sc

Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
scriptDir = fso.GetParentFolderName(WScript.ScriptFullName)
exe = scriptDir & "\LookSearch\LookSearch.exe"
launcher = scriptDir & "\client_launcher.vbs"

If Not fso.FileExists(exe) Then
  MsgBox "LookSearch.exe not found:" & vbCrLf & vbCrLf & exe, vbCritical, "LookSearch"
  WScript.Quit 1
End If

If Not fso.FileExists(launcher) Then
  MsgBox "client_launcher.vbs not found:" & vbCrLf & vbCrLf & launcher, vbCritical, "LookSearch"
  WScript.Quit 1
End If

desktop = sh.SpecialFolders("Desktop")
shortcutPath = desktop & "\医智互通数据查询.lnk"

Set sc = sh.CreateShortcut(shortcutPath)
sc.TargetPath = "wscript.exe"
sc.Arguments = """" & launcher & """"
sc.WorkingDirectory = scriptDir
sc.IconLocation = exe & ",0"
sc.Description = "LookSearch client"
sc.Save

MsgBox "Desktop shortcut created:" & vbCrLf & vbCrLf & shortcutPath, vbInformation, "LookSearch"
