@echo off
title QuickBite API demo
cd /d "%~dp0backend"
echo.
echo  QuickBite API demo - first run installs the Python packages (needs internet).
echo.
if not exist .venv (
  py -3 -m venv .venv 2>nul || python -m venv .venv
)
if not exist .venv\Scripts\activate.bat (
  echo  Could not create a Python environment. Install Python 3.10+ from python.org
  echo  and tick "Add python.exe to PATH" during setup, then run this file again.
  pause
  exit /b 1
)
call .venv\Scripts\activate.bat
python -m pip install -q --disable-pip-version-check -r requirements.txt
python main.py --open
pause
