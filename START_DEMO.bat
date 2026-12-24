@echo off
setlocal
cd /d "%~dp0"
echo.
echo KathaLoop - starting your local microdrama demo
where py >nul 2>nul
if %errorlevel%==0 (
    py -3 run.py --open
    goto finished
)
where python >nul 2>nul
if %errorlevel%==0 (
    python run.py --open
    goto finished
)
echo Python was not found. Install Python 3.10 or newer from python.org.
echo Enable "Add Python to PATH" during installation, then reopen this file.
:finished
echo.
echo The demo server has stopped. Read any error above before closing this window.
pause
