@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title SND Save Studio v3.4 BETA - Setup

echo Creates a local .venv folder and installs dependencies from PyPI.
echo Needs Python 3 and internet access on first setup.
echo Nothing will be installed system-wide and no game saves are edited.
echo.
choice /C YN /M "Proceed with setup"
if errorlevel 2 exit /b 1

py -3 --version >nul 2>&1 || goto missingpython
py -3 -c "import tkinter" >nul 2>&1 || goto missingtk
py -3 -m venv .venv || goto fail
".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto fail
".venv\Scripts\python.exe" -c "from cryptography.hazmat.primitives.ciphers import Cipher; import tkinter" || goto fail

echo.
echo Setup finished. You can now double-click START_EDITOR.cmd.
exit /b 0

:missingpython
echo Python 3 not found. Install from https://www.python.org/downloads/windows/
pause
exit /b 1
:missingtk
echo Python tkinter is missing. Reinstall Python 3 with Tcl/Tk support.
pause
exit /b 1
:fail
echo Setup was not completed. No game save was edited.
pause
exit /b 1
