@echo off
setlocal EnableExtensions DisableDelayedExpansion
cd /d "%~dp0"
call :findpython
if defined PYEXE goto :gitcheck
echo NXFusion requires Python 3.12 with Tcl/Tk. It can be installed using Windows Package Manager.
where winget.exe >nul 2>&1
if errorlevel 1 goto :manualpython
choice /C YN /M "Install official Python 3.12 for this Windows user"
if errorlevel 2 goto :manualpython
winget install --id Python.Python.3.12 --exact --source winget --scope user
if errorlevel 1 goto :manualpython
call :findpython
if not defined PYEXE goto :manualpython
:gitcheck
call :findgit
if not errorlevel 1 goto :launch
where winget.exe >nul 2>&1
if errorlevel 1 goto :gitmissing
choice /C YN /M "Install Git for NXFusion engine setup"
if errorlevel 2 goto :gitmissing
winget install --id Git.Git --exact --source winget
if errorlevel 1 goto :gitmissing
call :findgit
if not errorlevel 1 goto :launch
:gitmissing
echo Git not detected. The Studio can still open; game builds require Git. Restart NXFusion after installing Git.
:launch
echo Starting NXFusion Studio. Python packages are installed only in its private environment.
"%PYEXE%" %PYARG% bootstrap.py
if errorlevel 1 (pause & exit /b 1)
exit /b 0
:manualpython
echo Python setup was not completed. Install 64-bit Python 3.12 with Tcl/Tk from https://www.python.org/downloads/windows/ and reopen NXFusion.
pause
exit /b 1
:findpython
set "PYEXE="
set "PYARG="
for %%P in ("%LOCALAPPDATA%\Programs\Python\Python312\python.exe" "%ProgramFiles%\Python312\python.exe") do if not defined PYEXE if exist "%%~P" (
    "%%~P" -c "import tkinter,sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8" >nul 2>&1
    if not errorlevel 1 set "PYEXE=%%~P"
)
if defined PYEXE exit /b 0
py -3.12 -c "import tkinter,sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8" >nul 2>&1
if not errorlevel 1 (set "PYEXE=py" & set "PYARG=-3.12" & exit /b 0)
python -c "import tkinter,sys,struct; assert sys.version_info[:2]==(3,12) and struct.calcsize('P')==8" >nul 2>&1
if not errorlevel 1 set "PYEXE=python"
exit /b 0
:findgit
where git.exe >nul 2>&1
if not errorlevel 1 exit /b 0
if exist "%ProgramFiles%\Git\cmd\git.exe" set "PATH=%ProgramFiles%\Git\cmd;%PATH%"
if exist "%LOCALAPPDATA%\Programs\Git\cmd\git.exe" set "PATH=%LOCALAPPDATA%\Programs\Git\cmd;%PATH%"
where git.exe >nul 2>&1
exit /b %errorlevel%
