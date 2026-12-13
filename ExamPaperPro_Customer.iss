; ============================================================
;  Exam Paper Pro - customer installer
;  (SQLite wala app: koi PostgreSQL ya .env template nahi chahiye)
; ============================================================
;  Pehle build:   python -m PyInstaller ExamPaperPro.spec --noconfirm --clean
;                 (dist\ExamPaperPro banta hai, sirf ExamPaperPro.exe aur _internal)
;  Phir is file ko Inno Setup mein kholkar Compile karein (Ctrl+F9)
;  Bana: Output\ExamPaperProSetup.exe   <- ye school ko dena hai
;  Ye file E:\ExamPaperPro_Release mein rakhein (ExamPaperPro.ico aur dist yahin se uthte hain).

#define MyAppName "Exam Paper Pro"
#define MyAppVersion "1.1"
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
OutputBaseFilename=ExamPaperProSetup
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

[Dirs]
Name: "{app}\static\papers"

[Files]
; Sirf app ki files. School ka data (database, users, key, env, logo) kabhi install/update se nahi chhua jata.
Source: "dist\ExamPaperPro\*"; DestDir: "{app}"; Excludes: "exam_paper.db,exam_users.db,exampaper.env,exampaper.env.bak,secret.key,exampaper.log,phone_link.txt,license.key,.ep_state,pwa_icon.png,backups\*,*.bak,__pycache__\*"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
; Seedha ExamPaperPro.exe (icon exe ke andar hai). Koi .vbs ya tunnel yahan nahi.
Name: "{autodesktop}\{#MyAppName}"; Filename: "{app}\{#MainExe}"; WorkingDir: "{app}"; Tasks: desktopicon
Name: "{autoprograms}\{#MyAppName}"; Filename: "{app}\{#MainExe}"; WorkingDir: "{app}"

[Run]
Filename: "{app}\{#MainExe}"; Description: "Exam Paper Pro abhi kholein"; WorkingDir: "{app}"; Flags: nowait postinstall skipifsilent
