@echo off
cd /d %~dp0
echo === Exam Paper Pro build ===
python -m pip install --upgrade pyinstaller flask pillow python-docx
if errorlevel 1 goto fail
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
python -m PyInstaller --noconfirm --clean ExamPaperPro.spec
if errorlevel 1 goto fail
echo.
echo Build ho gaya: dist\ExamPaperPro\ExamPaperPro.exe
echo Ab Inno Setup mein ExamPaperPro.iss kholkar Compile (Ctrl+F9) karein. Setup file Output folder mein banegi.
pause
exit /b 0
:fail
echo.
echo BUILD FAIL. Upar ka error dekhein.
pause
exit /b 1
