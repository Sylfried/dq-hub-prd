@echo off
rem Debug mode of the port (dw_pc/debug.py): the game is chosen here, then its launcher runs with --debug (overlay, pause, frames, speed, web panel: keys F2 to F9).
rem The ROM: the hub's copy (data\games), else the one the port finds itself.
setlocal
choice /c 12 /n /m "Debug: 1 Dragon Warrior (NES), 2 Dragon Quest (Famicom)? [1/2] "
if errorlevel 2 ( set "FOLDER=famicom" ) else ( set "FOLDER=nes" )
set "GAMES=%~dp0..\..\data\games"
set "ROM="
for %%F in ("%GAMES%\nes\dq1\*.nes" "%GAMES%\nes\dq1\*.zip") do set "DW_US_ROM=%%~fF"
for %%F in ("%GAMES%\%FOLDER%\dq1\*.nes" "%GAMES%\%FOLDER%\dq1\*.zip") do set "ROM=%%~fF"
if defined ROM ( call "%~dp0launch_dw.bat" "%ROM%" --debug %* ) else ( call "%~dp0launch_dw.bat" --debug %* )
exit /b %errorlevel%
