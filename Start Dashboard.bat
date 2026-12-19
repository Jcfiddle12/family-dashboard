@echo off
cd /d "%~dp0"
set PY=
where py >nul 2>nul && set PY=py
if not defined PY where python >nul 2>nul && set PY=python
if not defined PY (
  echo Python was not found.
  echo Install it from https://www.python.org/downloads/ and tick "Add python.exe to PATH",
  echo then double-click this file again.
  pause
  exit /b
)
rem Windows needs the tzdata package for calendar time zones. Installed once, quietly.
%PY% -c "import zoneinfo; zoneinfo.ZoneInfo('America/Chicago')" >nul 2>nul || %PY% -m pip install --quiet tzdata
:run
%PY% server.py
echo.
echo The dashboard stopped. Starting it again in 5 seconds. Close this window to stop it for good.
timeout /t 5 /nobreak >nul
goto run
