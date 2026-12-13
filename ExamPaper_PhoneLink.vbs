' Exam Paper Pro - teachers ke phone ka link dikhata hai (usi WiFi se) aur clipboard par copy karta hai
Option Explicit
Dim fso, sh, appDir, f, link
Set fso = CreateObject("Scripting.FileSystemObject")
Set sh = CreateObject("WScript.Shell")
appDir = fso.GetParentFolderName(WScript.ScriptFullName)
link = ""
If fso.FileExists(appDir & "\phone_link.txt") Then
    Set f = fso.OpenTextFile(appDir & "\phone_link.txt", 1)
    link = Trim(f.ReadAll)
    f.Close
End If
If link = "" Then
    MsgBox "App abhi chalu nahi hai. Pehle desktop ke 'Exam Paper Pro' icon se kholein, phir ye dobara chalayein.", 48, "Exam Paper Pro"
Else
    sh.Run "cmd /c echo " & link & "| clip", 0, True
    MsgBox "Teachers apne phone ke Chrome mein (usi WiFi se) ye link kholein:" & vbCrLf & vbCrLf & link & vbCrLf & vbCrLf & "(Link copy ho gaya hai.)" & vbCrLf & "Chrome menu > 'Add to Home screen' se app jaisa icon ban jayega.", 64, "Exam Paper Pro - Phone"
End If
