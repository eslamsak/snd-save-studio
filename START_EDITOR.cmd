@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title SND Save Studio v3.4 BETA - Start

if not exist ".venv\Scripts\python.exe" (
  echo SND Save Studio v3.4 BETA - First run
  echo A local Python environment is required.
  echo You will be asked before any dependencies are installed.
  echo.
  call "%~dp0SETUP_WINDOWS.cmd"
  if errorlevel 1 goto failed
)

".venv\Scripts\python.exe" -m save_editor
if errorlevel 1 goto failed
exit /b 0

:failed
echo.
echo SND Save Studio could not start.
echo No save file is modified by this launcher.
echo See docs\WINDOWS_INSTALL.md for troubleshooting.
pause
exit /b 1
