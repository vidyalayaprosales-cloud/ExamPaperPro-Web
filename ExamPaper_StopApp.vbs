' Exam Paper Pro - band karein (sirf Exam Paper aur uska tunnel; VidyalayaPro ko nahi chhedta)
' "silent" argument dene par message nahi dikhata (uninstall ke time).
Option Explicit
Dim sh, wmi, p, silent
Set sh = CreateObject("WScript.Shell")
Set wmi = GetObject("winmgmts:\\.\root\cimv2")
silent = (WScript.Arguments.Count > 0)

For Each p In wmi.ExecQuery("SELECT * FROM Win32_Process WHERE Name='cloudflared.exe' AND CommandLine LIKE '%ep_tunnel.yml%'")
    p.Terminate
Next
sh.Run "taskkill /f /im ExamPaperPro.exe", 0, True
If Not silent Then MsgBox "Exam Paper Pro band ho gaya.", 64, "Exam Paper Pro"
