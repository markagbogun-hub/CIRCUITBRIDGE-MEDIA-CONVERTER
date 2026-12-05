@echo off
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
  echo Python was not found. Install Python 3.10+ from https://www.python.org/downloads/
  echo and tick "py launcher" during setup.
  pause
  exit /b 1
)
py -3 media_converter.py
if errorlevel 1 pause
