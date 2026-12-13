; ============================================================
;  Exam Paper Pro - customer installer
;  (SQLite wala app: koi PostgreSQL ya .env template nahi chahiye)
; ============================================================
;  Pehle build:   python -m PyInstaller ExamPaperPro.spec --noconfirm --clean
;                 (dist\ExamPaperPro banta hai, sirf ExamPaperPro.exe aur _internal)
;  Phir is file ko Inno Setup mein kholkar Compile karein (Ctrl+F9)
;  Bana: Output\ExamPaperProSetup.exe   <- ye school ko dena hai
;  Ye file E:\ExamPaperPro_Release mein rakhein (ExamPaperPro.ico aur dist yahin se uthte hain).
;
;  SCHOOL VERSION (v1.2): VidyalayaPro jaisa hidden start + auto-start + phone link + firewall.
;  Is file ke saath ye 5 .vbs files bhi isi folder mein honi chahiye:
;    ExamPaper_autostart.vbs, ExamPaper_launch.vbs, ExamPaper_StopApp.vbs,
;    ExamPaper_PhoneLink.vbs, ExamPaper_Firewall.vbs
;    trial_days.txt  (school trial ke din; 15 = 15 din. Badalna ho to is file ka number badlo, phir installer dobara banao)
;  Bana: Output\ExamPaperProSchoolSetup.exe (purana ExamPaperProSetup.exe nahi badalta)

#define MyAppName "Exam Paper Pro"
#define MyAppVersion "1.2"
#define MainExe "ExamPaperPro.exe"

[Setup]
AppId={{3F6A9C52-8B1D-4E7A-A2C4-5D9E0B7F1A63}
AppName={#MyAppName}
AppVersion={#MyAppVersion}
AppPublisher=AI Tech Channel
DefaultDirName={localappdata}\ExamPaperPro
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64
MinVersion=10.0
OutputDir=Output
OutputBaseFilename=ExamPaperProSchoolSetup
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
Name: "autostart"; Description: "Computer chalu hote hi apne aap start karein (sab teachers ke liye zaroori)"; GroupDescription: "Auto-start:"; Flags: checkedonce

[Dirs]
Name: "{app}\static\papers"

[Files]
; Sirf app ki files. School ka data (database, users, key, env, logo) kabhi install/update se nahi chhua jata.
Source: "dist\ExamPaperPro\*"; DestDir: "{app}"; Excludes: "exam_paper.db,exam_users.db,exampaper.env,exampaper.env.bak,secret.key,exampaper.log,phone_link.txt,license.key,.ep_state,pwa_icon.png,backups\*,*.bak,__pycache__\*"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "ExamPaper_autostart.vbs"; DestDir: "{app}"; Flags: ignoreversion
Source: "ExamPaper_launch.vbs"; DestDir: "{app}"; Flags: ignoreversion
Source: "ExamPaper_StopApp.vbs"; DestDir: "{app}"; Flags: ignoreversion
Source: "ExamPaper_PhoneLink.vbs"; DestDir: "{app}"; Flags: ignoreversion
Source: "ExamPaper_Firewall.vbs"; DestDir: "{app}"; Flags: ignoreversion
Source: "trial_days.txt"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
; Icons ab hidden .vbs se chalte hain (window nahi, server peeche chalta hai) - VidyalayaPro jaisa.
Name: "{autodesktop}\{#MyAppName}"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_launch.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\{#MainExe}"; Tasks: desktopicon
Name: "{autoprograms}\{#MyAppName}"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_launch.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\{#MainExe}"
Name: "{autoprograms}\{#MyAppName} - Phone link"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_PhoneLink.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\{#MainExe}"
Name: "{autoprograms}\{#MyAppName} - Band karein"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_StopApp.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\{#MainExe}"
Name: "{autoprograms}\{#MyAppName} - Mobile access allow (Admin)"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_Firewall.vbs"""; WorkingDir: "{app}"; IconFilename: "{app}\{#MainExe}"
Name: "{userstartup}\{#MyAppName} AutoStart"; Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_autostart.vbs"""; WorkingDir: "{app}"; Tasks: autostart

[Run]
Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_Firewall.vbs"""; Description: "Phone/WiFi access allow karein (Admin permission poochega)"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent
Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_launch.vbs"""; Description: "Exam Paper Pro abhi kholein"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{sys}\wscript.exe"; Parameters: """{app}\ExamPaper_StopApp.vbs"" silent"; Flags: runhidden; RunOnceId: "StopExamPaperPro"
