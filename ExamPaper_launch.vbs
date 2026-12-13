' Exam Paper Pro - desktop icon / Start Menu launcher (VidyalayaPro ke launch_hidden.vbs jaisa)
' App band ho to hidden start karta hai, phir app-window mein kholta hai.
Option Explicit
Dim fso, sh, wmi, appDir, procs, i, url
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
appDir = fso.GetParentFolderName(WScript.ScriptFullName)
Set wmi = GetObject("winmgmts:\\.\root\cimv2")

Set procs = wmi.ExecQuery("SELECT * FROM Win32_Process WHERE Name='ExamPaperPro.exe'")
If procs.Count = 0 Then
    If fso.FileExists(appDir & "\phone_link.txt") Then fso.DeleteFile appDir & "\phone_link.txt"
    sh.Run "wscript.exe """ & appDir & "\ExamPaper_autostart.vbs""", 0, False
    ' launcher start hote hi phone_link.txt likhta hai: wahi "ready" ka signal hai (max 30 sec)
    For i = 1 To 60
        WScript.Sleep 500
        If fso.FileExists(appDir & "\phone_link.txt") Then Exit For
    Next
    WScript.Sleep 1000
End If

url = "http://127.0.0.1:5055/auto/"
On Error Resume Next
sh.Run "msedge --app=" & url, 1, False
If Err.Number <> 0 Then
    Err.Clear
    sh.Run url, 1, False
End If
