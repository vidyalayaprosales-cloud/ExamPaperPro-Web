' Exam Paper Pro - WiFi/mobile access ke liye Windows Firewall mein allow rule (ek baar, Admin permission poochega)
Option Explicit
Dim fso, sh, shApp, appDir, exe, cmd
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
Set shApp = CreateObject("Shell.Application")
appDir = fso.GetParentFolderName(WScript.ScriptFullName)
exe = appDir & "\ExamPaperPro.exe"
cmd = "/c netsh advfirewall firewall delete rule name=""Exam Paper Pro"" >nul 2>&1 & netsh advfirewall firewall add rule name=""Exam Paper Pro"" dir=in action=allow program=""" & exe & """ enable=yes profile=any"
shApp.ShellExecute "cmd.exe", cmd, "", "runas", 0
MsgBox "Agar Windows ne Admin permission poochi thi aur aapne Yes kiya, to phone/WiFi access chalu ho gaya." & vbCrLf & "(Permission nahi aayi to ye file dobara chalayein.)", 64, "Exam Paper Pro"
