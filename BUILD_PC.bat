@echo off
setlocal EnableExtensions
cd /d "%~dp0"
title CircuitBridge Media Converter - PC Build
echo ============================================================
echo   CircuitBridge Media Converter - one-click Windows build
echo ============================================================
echo.

rem ---------------------------------------------------------------- 1. Python
echo [1/8] Checking Python...
set "PY="
where py >nul 2>nul
if not errorlevel 1 set "PY=py -3"
if not defined PY (
  where python >nul 2>nul
  if not errorlevel 1 set "PY=python"
)
if not defined PY goto :nopython
%PY% -c "import sys; sys.exit(0 if sys.version_info >= (3,10) else 1)" >nul 2>nul
if errorlevel 1 goto :nopython
%PY% -c "import tkinter" >nul 2>nul
if errorlevel 1 goto :notk
echo       OK
goto :venv

:nopython
echo.
echo   Python 3.10 or newer was not found.
where winget >nul 2>nul
if errorlevel 1 goto :pydownload
choice /c YN /m "  Install Python 3.12 now using winget"
if errorlevel 2 goto :pydownload
winget install -e --id Python.Python.3.12 --accept-package-agreements --accept-source-agreements
echo.
echo   Python installed. Close this window and run BUILD_PC.bat again.
pause
exit /b 0
:pydownload
echo   Download it from https://www.python.org/downloads/ (tick "py launcher" and "tcl/tk").
start "" https://www.python.org/downloads/
pause
exit /b 1
:notk
echo.
echo   This Python has no Tkinter. Re-run the Python installer, choose Modify,
echo   and tick "tcl/tk and IDLE".
pause
exit /b 1

rem ------------------------------------------------------------ 2. Environment
:venv
echo [2/8] Preparing build environment (.venv)...
if not exist .venv\Scripts\python.exe (
  %PY% -m venv .venv
  if errorlevel 1 goto :fail
)
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip >nul
python -m pip install -r requirements-build.txt
if errorlevel 1 goto :fail
rem Optional: drag-and-drop support. If this fails the app still works (Add Files / Add Folder).
python -m pip install tkinterdnd2
if errorlevel 1 echo       (tkinterdnd2 not installed - the app will be built without drag-and-drop)

rem ------------------------------------------------------------------ 3. Tests
echo [3/8] Running self-tests...
python -m unittest discover -s tests >build_test.log 2>&1
if errorlevel 1 goto :testsfailed
echo       OK  - FFmpeg-dependent tests are skipped when FFmpeg is not installed.
goto :ffmpegstep
:testsfailed
echo.
echo   Self-tests FAILED. Details are in build_test.log
choice /c YN /t 20 /d N /m "  Continue building anyway"
if errorlevel 2 goto :fail
:ffmpegstep

rem ---------------------------------------------------------------- 4. FFmpeg
echo [4/8] FFmpeg...
if exist ffmpeg\ffmpeg.exe goto :ffready
where ffmpeg >nul 2>nul
if errorlevel 1 goto :ffnone
where ffprobe >nul 2>nul
if errorlevel 1 goto :ffnone
where ffplay >nul 2>nul
if errorlevel 1 goto :ffnone
echo       FFmpeg was found on this PC. Bundle it inside the app so end users
echo       do not need to install FFmpeg? (Check your FFmpeg build's licence first.)
choice /c YN /t 15 /d N /m "      Bundle FFmpeg"
if errorlevel 2 goto :ffnone
mkdir ffmpeg >nul 2>nul
for /f "delims=" %%F in ('where ffmpeg') do copy /y "%%F" ffmpeg\ >nul & goto :ffcopy2
:ffcopy2
for /f "delims=" %%F in ('where ffprobe') do copy /y "%%F" ffmpeg\ >nul & goto :ffcopy3
:ffcopy3
for /f "delims=" %%F in ('where ffplay') do copy /y "%%F" ffmpeg\ >nul & goto :ffready
:ffready
echo       Bundling FFmpeg from the "ffmpeg" folder.
goto :build
:ffnone
echo       FFmpeg is not bundled yet. Download a ready-made FFmpeg now and include it in the app,
echo       so users never see an "FFmpeg not found" message? (about 80 MB, needs internet.
echo       It is a GPL build from gyan.dev - check the licence before you redistribute.)
choice /c YN /t 20 /d N /m "      Download and bundle FFmpeg"
if errorlevel 2 goto :ffskip
powershell -NoProfile -ExecutionPolicy Bypass -Command "$ErrorActionPreference='Stop'; $t=Join-Path $env:TEMP 'cb_ffmpeg'; if(Test-Path $t){Remove-Item $t -Recurse -Force}; New-Item -ItemType Directory $t | Out-Null; [Net.ServicePointManager]::SecurityProtocol=[Net.SecurityProtocolType]::Tls12; Invoke-WebRequest 'https://www.gyan.dev/ffmpeg/builds/ffmpeg-release-essentials.zip' -OutFile (Join-Path $t 'ff.zip'); Expand-Archive (Join-Path $t 'ff.zip') -DestinationPath $t -Force; New-Item -ItemType Directory ffmpeg -Force | Out-Null; Get-ChildItem $t -Recurse -Include ffmpeg.exe,ffprobe.exe,ffplay.exe | Copy-Item -Destination ffmpeg -Force"
if exist ffmpeg\ffmpeg.exe if exist ffmpeg\ffprobe.exe if exist ffmpeg\ffplay.exe goto :ffready
echo       Download failed - continuing without a bundled FFmpeg.
:ffskip
echo       Not bundling FFmpeg - the app will use FFmpeg from PATH on the target PC (or offer to install it).

rem ------------------------------------------------------------ 5. PyInstaller
:build
echo [5/8] Building the app with PyInstaller...
if exist build rmdir /s /q build
if exist dist rmdir /s /q dist
set "ICONOPT="
set "DATAOPT="
set "VEROPT="
set "DNDOPT="
python -c "import tkinterdnd2" >nul 2>nul
if not errorlevel 1 set "DNDOPT=--collect-all=tkinterdnd2"
if exist app.ico set "ICONOPT=--icon=app.ico"
if exist app.ico set "DATAOPT=--add-data=app.ico;."
if exist version_info.txt set "VEROPT=--version-file=version_info.txt"
python -m PyInstaller --noconfirm --clean --windowed --onedir --name CircuitBridgeMediaConverter --hidden-import cb_core %ICONOPT% %DATAOPT% %VEROPT% %DNDOPT% media_converter.py
if errorlevel 1 goto :fail
if exist ffmpeg\ffmpeg.exe xcopy /e /i /y ffmpeg dist\CircuitBridgeMediaConverter\ffmpeg >nul

rem --------------------------------------------------------- 6. Portable ZIP
echo [6/8] Creating portable ZIP...
for /f "delims=" %%V in ('python -c "import cb_core; print(cb_core.VERSION)"') do set "VER=%%V"
if not exist release mkdir release
set "PORTABLE=release\CircuitBridge_Media_Converter_v%VER%_portable.zip"
if exist "%PORTABLE%" del /q "%PORTABLE%"
powershell -NoProfile -Command "Compress-Archive -Path 'dist\CircuitBridgeMediaConverter\*' -DestinationPath '%PORTABLE%' -Force"
if errorlevel 1 goto :fail

rem ------------------------------------------------------------ 7. Installer
echo [7/8] Creating installer (Inno Setup 6.3+)...
set "ISCC=%ProgramFiles(x86)%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%ProgramFiles%\Inno Setup 6\ISCC.exe"
if not exist "%ISCC%" set "ISCC=%LocalAppData%\Programs\Inno Setup 6\ISCC.exe"
if exist "%ISCC%" goto :installer
echo       Inno Setup not found - skipping the installer.
where winget >nul 2>nul
if errorlevel 1 goto :done
echo       (Install it with:  winget install -e --id JRSoftware.InnoSetup  then run this file again.)
goto :done
:installer
"%ISCC%" /Qp /DMyAppVersion=%VER% CircuitBridgeMediaConverter.iss
if errorlevel 1 goto :fail

:done
echo [8/8] Done.
echo.
echo ============================================================
echo   BUILD COMPLETE   (version %VER%)
echo ============================================================
echo   App folder : dist\CircuitBridgeMediaConverter\CircuitBridgeMediaConverter.exe
echo   Portable   : %PORTABLE%
if exist "release\CircuitBridge_Media_Converter_Setup_v%VER%.exe" echo   Installer  : release\CircuitBridge_Media_Converter_Setup_v%VER%.exe
echo.
if exist release start "" explorer release
pause
exit /b 0

:fail
echo.
echo ============================================================
echo   BUILD FAILED - read the messages above.
echo ============================================================
pause
exit /b 1
