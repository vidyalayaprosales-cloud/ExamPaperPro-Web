' Exam Paper Pro - hidden autostart (VidyalayaPro ke customer_autostart.vbs jaisa)
' App ko bina window ke chalata hai (server + LAN/WiFi). Agar folder mein cloudflared.exe aur
' ep_tunnel.yml ho to tunnel bhi chalata hai (HTTPS = mobile par asli "App install").
Option Explicit
Dim fso, sh, wmi, appDir, exe, procs, tun, cf, cfg
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
appDir = fso.GetParentFolderName(WScript.ScriptFullName)
exe = appDir & "\ExamPaperPro.exe"
If Not fso.FileExists(exe) Then WScript.Quit
sh.CurrentDirectory = appDir
Set wmi = GetObject("winmgmts:\\.\root\cimv2")

Set procs = wmi.ExecQuery("SELECT * FROM Win32_Process WHERE Name='ExamPaperPro.exe'")
If procs.Count = 0 Then
    sh.Environment("Process")("EXAMPAPER_HEADLESS") = "1"
    sh.Environment("Process")("EXAMPAPER_LAN") = "1"
    sh.Run """" & exe & """", 0, False
End If

' Optional tunnel (sirf tab jab dono files folder mein hon)
cf = appDir & "\cloudflared.exe"
cfg = appDir & "\ep_tunnel.yml"
If fso.FileExists(cf) And fso.FileExists(cfg) Then
    WScript.Sleep 12000
    Set tun = wmi.ExecQuery("SELECT * FROM Win32_Process WHERE Name='cloudflared.exe' AND CommandLine LIKE '%ep_tunnel.yml%'")
    If tun.Count = 0 Then
        sh.Run """" & cf & """ tunnel --config """ & cfg & """ run", 0, False
    End If
End If
