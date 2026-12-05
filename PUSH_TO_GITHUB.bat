@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title Upload CircuitBridge Media Converter to GitHub
echo ============================================================
echo   Upload this project to GitHub (one time), then build online
echo ============================================================
echo.
where git >nul 2>nul
if errorlevel 1 (
  echo Git is not installed.
  where winget >nul 2>nul
  if not errorlevel 1 echo Install it with:  winget install -e --id Git.Git   then run this file again.
  if errorlevel 1 echo Download it from https://git-scm.com/download/win
  pause
  exit /b 1
)
echo 1. Go to https://github.com/new and create an EMPTY repository
echo    (no README, no .gitignore). Private is fine.
echo 2. Copy its address, e.g.  https://github.com/yourname/circuitbridge-media-converter.git
echo.
set /p REPO="Paste the repository address here: "
if "%REPO%"=="" goto :fail
if not exist .git git init -b main
git add -A
git commit -m "CircuitBridge Media Converter" >nul 2>nul
git branch -M main
git remote remove origin >nul 2>nul
git remote add origin %REPO%
git push -u origin main
if errorlevel 1 goto :fail
echo.
echo ============================================================
echo   Uploaded. Now open your repository on GitHub:
echo     Actions  >  Build Windows installer  >  Run workflow
echo   After about 5-10 minutes, open the finished run and download
echo   the installer and portable ZIP from "Artifacts".
echo ============================================================
pause
exit /b 0
:fail
echo.
echo Upload failed - read the messages above.
pause
exit /b 1
