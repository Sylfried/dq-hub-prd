@echo off
rem The hub of the Dragon Quest Project: a local page in a window or the browser (python -m hub). Its Python environment: .venv (created once).
setlocal
cd /d "%~dp0"
title DQ HUB

rem --- Python: a stable version first
set "PY="
for %%V in (3.13 3.12 3.14) do (
  if not defined PY (
    py -%%V -c "import sys" >nul 2>nul && set "PY=py -%%V"
  )
)
if not defined PY (
  python -c "import sys" >nul 2>nul && set "PY=python"
)
if not defined PY (
  echo Python 3.12, 3.13 or 3.14 is needed: https://www.python.org/downloads/ ^(tick "Add python.exe to PATH"^).
  pause
  exit /b 1
)

rem --- a .venv copied from another PC does not work: it is rebuilt
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys" >nul 2>nul
  if errorlevel 1 rd /s /q ".venv"
)
if not exist ".venv\Scripts\python.exe" (
  echo Creating the Python environment of the hub ^(once^)...
  %PY% -m venv .venv
  if errorlevel 1 ( echo The Python environment could not be created. & pause & exit /b 1 )
)

rem --- the modules (optional: without the window module the page opens in Edge or the browser); installed again when
rem     hub\requirements.txt changed (.venv\hub_modules_ok.txt keeps a copy of the list installed)
fc /b "hub\requirements.txt" ".venv\hub_modules_ok.txt" >nul 2>nul
if errorlevel 1 (
  echo Installing the modules of the hub ^(internet needed^)...
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r "hub\requirements.txt"
  if errorlevel 1 (
    echo The modules could not all be installed: the hub opens in Edge instead, or without the games' fonts.
  ) else (
    copy /y "hub\requirements.txt" ".venv\hub_modules_ok.txt" >nul
  )
)

rem --- the hub without a console (Sylfried, 2026-12-06): its window (--browser: the browser); it closes with it, every
rem     process it started too; an error is shown in a message (details in data\logs\hub.log). In a console, with its
rem     questions and Ctrl+C: ".venv\Scripts\python.exe" -m hub
rem     This console says where the hub is once its page is shown (its address, port...: data\logs\hub-start.log), then
rem     closes at once (Sylfried, 2026-12-06).
del "data\logs\hub-start.log" >nul 2>nul
start "" ".venv\Scripts\pythonw.exe" -m hub %*
echo Starting the hub...
".venv\Scripts\python.exe" -c "import hub, sys; sys.exit(hub.started())"
if errorlevel 1 pause
