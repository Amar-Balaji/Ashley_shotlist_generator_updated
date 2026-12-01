@echo off
cd /d "%~dp0"
title PIM Export Helper
where python >nul 2>&1
if errorlevel 1 (
  echo ERROR: Python is not installed or not in PATH.
  pause
  exit /b 1
)
python -c "import playwright" >nul 2>&1
if errorlevel 1 (
  echo First run: installing Playwright...
  python -m pip install playwright
)
python pim_local_server.py
pause
