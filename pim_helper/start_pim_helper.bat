@echo off
setlocal
cd /d "%~dp0"
title PIM Export Helper

rem ==========================================================================
rem  PIM Export Helper - one-click setup + start
rem  First run on a new PC installs everything it needs (no admin rights):
rem    1. Python 3.12 (per-user, private copy) if no usable Python is found
rem    2. A private virtual environment (.venv) inside this folder
rem    3. Playwright (from requirements.txt)
rem  Later runs skip straight to starting the helper.
rem ==========================================================================

set "PY_VERSION=3.12.8"
set "PY_URL=https://www.python.org/ftp/python/%PY_VERSION%/python-%PY_VERSION%-amd64.exe"
set "PRIVATE_PY_DIR=%LOCALAPPDATA%\PIM_Helper\Python312"
set "VENV=%~dp0.venv"
set "VPY=%VENV%\Scripts\python.exe"
set "BASE_PY="

rem ---- Already set up? Go straight to start ---------------------------------
if not exist "%VPY%" goto setup
"%VPY%" -c "import playwright" >nul 2>&1
if not errorlevel 1 goto check_edge

:setup

echo.
echo ==============================================
echo   PIM Export Helper - first-time setup
echo ==============================================
echo.

rem ---- 1. Find a usable Python (3.9+) ---------------------------------------
rem  Skips the Microsoft Store "python" stub, which is not a real install.
call :try_python "%PRIVATE_PY_DIR%\python.exe"
if defined BASE_PY goto have_python
call :try_python py -3
if defined BASE_PY goto have_python
call :try_python python
if defined BASE_PY goto have_python

echo [1/3] Python not found. Downloading Python %PY_VERSION% ...
set "PY_SETUP=%TEMP%\python-%PY_VERSION%-amd64.exe"
curl -L --fail --silent --show-error -o "%PY_SETUP%" "%PY_URL%"
if not errorlevel 1 goto py_downloaded
echo       curl failed, trying PowerShell ...
powershell -NoProfile -ExecutionPolicy Bypass -Command "[Net.ServicePointManager]::SecurityProtocol='Tls12'; Invoke-WebRequest -UseBasicParsing -Uri '%PY_URL%' -OutFile '%PY_SETUP%'"
:py_downloaded
if not exist "%PY_SETUP%" goto fail_download

echo       Installing Python for this user only (no admin needed) ...
"%PY_SETUP%" /quiet InstallAllUsers=0 PrependPath=0 Include_launcher=0 Include_test=0 Include_doc=0 Shortcuts=0 TargetDir="%PRIVATE_PY_DIR%"
del "%PY_SETUP%" >nul 2>&1
call :try_python "%PRIVATE_PY_DIR%\python.exe"
if not defined BASE_PY goto fail_python_install

:have_python
echo [1/3] Python OK

rem ---- 2. Private virtual environment ---------------------------------------
if exist "%VPY%" goto venv_ok
echo [2/3] Creating private environment ...
%BASE_PY% -m venv "%VENV%"
if errorlevel 1 goto fail_venv
:venv_ok
echo [2/3] Environment OK

rem ---- 3. Packages -----------------------------------------------------------
echo [3/3] Installing packages (Playwright) ...
"%VPY%" -m pip install --disable-pip-version-check -q --upgrade pip >nul 2>&1
"%VPY%" -m pip install --disable-pip-version-check -q -r requirements.txt
if not errorlevel 1 goto pip_ok
echo       Retrying for company network / proxy ...
"%VPY%" -m pip install --disable-pip-version-check -q -r requirements.txt --trusted-host pypi.org --trusted-host files.pythonhosted.org
if errorlevel 1 goto fail_pip
:pip_ok
echo [3/3] Packages OK
echo.
echo Setup complete.

rem ---- Microsoft Edge (used by the export) ----------------------------------
:check_edge
if exist "%ProgramFiles(x86)%\Microsoft\Edge\Application\msedge.exe" goto start
if exist "%ProgramFiles%\Microsoft\Edge\Application\msedge.exe" goto start
if exist "%LOCALAPPDATA%\Microsoft\Edge\Application\msedge.exe" goto start
echo.
echo WARNING: Microsoft Edge was not found. The inRiver export runs in Edge.
echo          Install Edge, or ask IT, then run this file again.
echo.

:start
echo.
echo ==============================================
echo   PIM Export Helper is running.
echo   Keep this window open while you use the
echo   Shot-list Generator. Close it to stop.
echo ==============================================
echo.
"%VPY%" pim_local_server.py
echo.
echo The helper stopped.
pause
exit /b 0

rem ===========================================================================
:try_python
rem  Sets BASE_PY if the given command is a real Python 3.9+.
%* -c "import sys, venv; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>&1
if not errorlevel 1 set "BASE_PY=%*"
exit /b 0

:fail_download
echo.
echo ERROR: Couldn't download Python. Check the internet connection, or
echo        install Python 3.10+ from python.org yourself and run this again.
goto fail

:fail_python_install
echo.
echo ERROR: Python didn't install. Your PC may block installers.
echo        Ask IT to install Python 3.10+ (or allow it), then run this again.
goto fail

:fail_venv
echo.
echo ERROR: Couldn't create the private environment in:
echo        %VENV%
echo        Move this folder somewhere you can write to (e.g. C:\PIM_Helper).
goto fail

:fail_pip
echo.
echo ERROR: Couldn't install Playwright. The company network may block
echo        pypi.org. Ask IT to allow pypi.org and files.pythonhosted.org.
goto fail

:fail
echo.
pause
exit /b 1
