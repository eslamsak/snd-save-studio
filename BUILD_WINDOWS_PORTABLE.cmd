@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title SND Save Studio v3.4 BETA - Build Portable Windows Folder

echo This builds an UNSIGNED portable app. It has NOT been independently scanned.
echo Python 3 and internet access are required to install build dependencies.
echo Build output: dist\SND_Save_Studio\SND_Save_Studio.exe
echo.
choice /C YN /M "Build portable Windows application"
if errorlevel 2 exit /b 1
py -3 --version >nul 2>&1 || goto fail
py -3 -m venv .build_env || goto fail
".build_env\Scripts\python.exe" -m pip install -r requirements.txt -r requirements-build.txt || goto fail
".build_env\Scripts\python.exe" -m tools.release_audit || goto fail
".build_env\Scripts\python.exe" -m unittest discover -s tests -p "test_*.py" || goto fail
".build_env\Scripts\python.exe" -m PyInstaller --clean --noconfirm --onedir --windowed --noupx --name SND_Save_Studio --icon assets\SND_Save_Studio.ico --collect-data save_editor launch_snd.py || goto fail
if not exist "dist\SND_Save_Studio\SND_Save_Studio.exe" goto fail
certutil -hashfile "dist\SND_Save_Studio\SND_Save_Studio.exe" SHA256

echo.
echo Build created. Keep the ENTIRE dist\SND_Save_Studio folder together.
echo Test on Windows and scan it before any public binary release.
pause
exit /b 0
:fail
echo Build failed or a preflight check failed. No verified EXE was produced.
pause
exit /b 1
