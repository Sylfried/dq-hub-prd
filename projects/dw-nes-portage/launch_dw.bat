@echo off
rem Dragon Warrior - PC port: creates the Python environment once (.venv), installs the modules, then starts the game.
rem Arguments are passed to the game (python -m dw_pc --help).
setlocal
cd /d "%~dp0"

rem --- 1. Python: a stable version with precompiled packages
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

rem --- 2. the environment: a .venv copied from another PC does not work (it points to that PC's Python), it is rebuilt
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys" >nul 2>nul
  if errorlevel 1 rd /s /q ".venv"
)
if not exist ".venv\Scripts\python.exe" (
  echo Creating the Python environment ^(once only^)...
  %PY% -m venv .venv
  if errorlevel 1 (
    echo The Python environment could not be created.
    pause
    exit /b 1
  )
)

rem --- 3. the modules: installed again whenever requirements.txt changes
fc /b "requirements.txt" ".venv\requirements.txt" >nul 2>nul
if errorlevel 1 (
  echo Installing the modules ^(internet needed, once only^)...
  ".venv\Scripts\python.exe" -m pip install --disable-pip-version-check -q -r "requirements.txt"
  if errorlevel 1 (
    echo The modules could not be installed.
    pause
    exit /b 1
  )
  copy /y "requirements.txt" ".venv\requirements.txt" >nul
)

rem --- (the hub's installation prepares the environment alone: DW_PREPARE=1, the game not started)
if defined DW_PREPARE exit /b 0

rem --- 4. the game
".venv\Scripts\python.exe" -m dw_pc %*
set "RC=%errorlevel%"
if not "%RC%"=="0" pause
exit /b %RC%
