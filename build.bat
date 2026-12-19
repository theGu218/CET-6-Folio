@echo off
setlocal
cd /d "%~dp0"
python -B tools\package_desktop.py
exit /b %errorlevel%
