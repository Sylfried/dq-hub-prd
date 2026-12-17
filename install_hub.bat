@echo off
rem Installs the hub of the Dragon Quest Project on this PC: Python, the hub's own Python environment (.venv), its modules,
rem the window component, the player's game files gathered in data\games, shortcuts on the Desktop and in the Start menu.
rem   install_hub.bat               install (questions answered with Enter: the default)
rem   install_hub.bat --yes         install without questions
rem   install_hub.bat --uninstall   remove the shortcuts (the folder and the data stay)
setlocal
cd /d "%~dp0"
title DQ HUB - installation

call :find_python
if not defined PY (
  echo.
  echo  Python 3.12, 3.13 or 3.14 is needed. / Python 3.12, 3.13 ou 3.14 est necessaire.
  where winget >nul 2>nul
  if errorlevel 1 goto :python_by_hand
  choice /c YN /m " Install Python 3.13 now (winget)? / Installer Python 3.13 maintenant (winget) ? Y = oui"
  if errorlevel 2 goto :python_by_hand
  winget install -e --id Python.Python.3.13 --scope user --accept-package-agreements --accept-source-agreements
  call :find_python
)
if not defined PY (
  echo.
  echo  Python is installed: run install_hub.bat again. / Python est installe : relancez install_hub.bat.
  pause
  exit /b 1
)

rem --- the hub's own Python environment (a .venv copied from another PC does not work: it is rebuilt)
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -c "import sys" >nul 2>nul
  if errorlevel 1 rd /s /q ".venv"
)
if not exist ".venv\Scripts\python.exe" (
  echo  Creating the Python environment of the hub... / Creation de l'environnement Python du hub...
  %PY% -m venv .venv
  if errorlevel 1 (
    echo  The Python environment could not be created. / L'environnement Python n'a pas pu etre cree.
    pause
    exit /b 1
  )
)

rem --- the other steps, in Python (hub\install.py)
".venv\Scripts\python.exe" -m hub.install %*
set "CODE=%errorlevel%"
rem (done: closed at once, whatever the answer; an error stays shown)
if not "%CODE%"=="0" (
  echo.
  pause
)
exit /b %CODE%

:find_python
set "PY="
for %%V in (3.13 3.12 3.14) do (
  if not defined PY (
    py -%%V -c "import sys" >nul 2>nul && set "PY=py -%%V"
  )
)
if not defined PY (
  python -c "import sys; sys.exit(0 if (3, 12) <= sys.version_info[:2] <= (3, 14) else 1)" >nul 2>nul && set "PY=python"
)
exit /b

:python_by_hand
echo  Install Python from https://www.python.org/downloads/ (tick "Add python.exe to PATH"), then run install_hub.bat again.
echo  Installez Python depuis https://www.python.org/downloads/ (cochez "Add python.exe to PATH"), puis relancez install_hub.bat.
start "" "https://www.python.org/downloads/"
pause
exit /b 1
