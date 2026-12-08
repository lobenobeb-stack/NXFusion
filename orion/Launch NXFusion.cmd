@echo off
setlocal
cd /d "%~dp0"
py -3.12 "%~dp0install_nxfusion.py" --launch
if errorlevel 1 pause
