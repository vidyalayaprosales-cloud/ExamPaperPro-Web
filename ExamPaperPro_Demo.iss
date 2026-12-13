; Exam Paper Pro - DEMO installer (15-din trial + sample data)
#define MyAppName "Exam Paper Pro (Demo)"
#define MyAppVersion "1.2-demo"
#define MainExe "ExamPaperPro.exe"

[Setup]
AppId={{3F6A9C52-8B1D-4E7A-A2C4-5D9E0B7F1A99}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=AI Tech Channel
DefaultDirName={localappdata}\ExamPaperProDemo
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
MinVersion=10.0
OutputDir=Output
OutputBaseFilename=ExamPaperProDemoSetup
SetupIconFile=ExamPaperPro.ico
UninstallDisplayIcon={app}\{#MainExe}
CloseApplications=yes
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "english"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "Desktop par icon banayein"; GroupDescription: "Icon:"; Flags: checkedonce
Name: "autostart"; Description: "Computer chalu hote hi apne aap start karein"; GroupDescription: "Auto-start:"; Flags: checkedonce

[Dirs]
Name: "{app}\static\papers"

[Files]
; App ki files (data files kabhi overwrite nahi hoti)
Source: "dist\ExamPaperPro\*"; DestDir: "{app}"; Excludes: "exam_paper.db,exam_users.db,exampaper.env,exampaper.env.bak,secret.key,exampaper.log,phone_link.txt,license.key,.ep_state,pwa_icon.png,backups\*,*.bak,__pycache__\*"; Flags: ignoreversion recursesubdirs createallsubdirs

Source: "ExamPaper_autostart.vbs"; DestDir: "{app}"; Flags: ignoreversion
Source: "ExamPaper_launch.vbs";    DestDir: "{app}"; Flags: ignoreversion
Source: "ExamPaper_StopApp.vbs";   DestDir: "{app}"; Flags: ignoreversion
Source: "ExamPaper_PhoneLink.vbs"; DestDir: "{app}"; Flags: ignoreversion
Source: "ExamPaper_Firewall.vbs";  DestDir: "{app}"; Flags: ignoreversion
Source: "trial_days.txt";          DestDir: "{app}"; Flags: ignoreversion

; Demo ke sample DB - sirf pehli baar (reinstall par user ka data nahi mitega)
Source: "demo_build\exam_paper.db"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall
Source: "demo_build\exam_users.db"; DestDir: "{app}"; Flags: onlyifdoesntexist uninsneveruninstall

[Icons]
Name: "{autodesktop}\{#MyAppName}"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_launch.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\{#MainExe}"; Tasks: desktopicon
Name: "{autoprograms}\{#MyAppName}"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_launch.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\{#MainExe}"
Name: "{autoprograms}\{#MyAppName} - Phone link"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_PhoneLink.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\{#MainExe}"
Name: "{autoprograms}\{#MyAppName} - Band karein"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_StopApp.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\{#MainExe}"
Name: "{autoprograms}\{#MyAppName} - Mobile access allow (Admin)"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_Firewall.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\{#MainExe}"
Name: "{userstartup}\{#MyAppName} AutoStart"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_autostart.vbs"""; WorkingDir: "{app}"; Tasks: autostart

[Run]
Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_Firewall.vbs"""; Description: "Phone/WiFi access allow karein"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent
Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_launch.vbs""";   Description: "Exam Paper Pro (Demo) kholein"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_StopApp.vbs"" silent"; Flags: runhidden; RunOnceId: "StopExamPaperProDemo"