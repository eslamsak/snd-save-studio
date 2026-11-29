@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title SND Save Studio v3.6 BETA - Build Single EXE

echo This builds an UNSIGNED single-file EXE. Antivirus false positives may occur.
echo A single EXE may start slower than the portable-folder version.
echo Build output: dist\SND_Save_Studio.exe
echo.
choice /C YN /M "Build optional single EXE"
if errorlevel 2 exit /b 1
py -3 --version >nul 2>&1 || goto fail
py -3 -m venv .build_env || goto fail
".build_env\Scripts\python.exe" -m pip install -r requirements.txt -r requirements-build.txt || goto fail
".build_env\Scripts\python.exe" -m tools.release_audit || goto fail
".build_env\Scripts\python.exe" -m unittest discover -s tests -p "test_*.py" || goto fail
".build_env\Scripts\python.exe" -m PyInstaller --clean --noconfirm --onefile --windowed --noupx --name SND_Save_Studio --icon assets\SND_Save_Studio.ico --collect-data save_editor launch_snd.py || goto fail
if not exist "dist\SND_Save_Studio.exe" goto fail
certutil -hashfile "dist\SND_Save_Studio.exe" SHA256

echo.
echo Build created. Test on Windows and scan it before any public binary release.
pause
exit /b 0
:fail
echo Build failed or a preflight check failed. No verified EXE was produced.
pause
exit /b 1
