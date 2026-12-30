@echo off
rem Starts DQ HUB, the only file to open: this console closes at once. On a new PC, hub\first_start.ps1 first installs what the hub needs, in a window
rem of its own; what an update changed is then installed and prepared by the hub on its loading screen (hub\__main__.py).
rem Its arguments are the hub's (--browser: in the browser).
cd /d "%~dp0"
title DQ HUB
if not exist "hub\first_start.ps1" (
  echo Extract the whole folder first, then open its launch_hub.bat.
  echo Extrayez d'abord tout le dossier, puis ouvrez son launch_hub.bat.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -c "import sys, importlib.util as u; sys.exit(u.find_spec('webview') is None)" >nul 2>nul
if not errorlevel 1 (
  start "" ".venv\Scripts\pythonw.exe" -m hub %*
  exit /b
)
set "DQ_HUB=%~dp0"
powershell -NoProfile -ExecutionPolicy Bypass -Command "Start-Process powershell -WindowStyle Hidden -ArgumentList ('-NoProfile -ExecutionPolicy Bypass -File \"' + $env:DQ_HUB + 'hub\first_start.ps1\" %*')"
if errorlevel 1 pause
