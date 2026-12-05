@echo off
cd /d "%~dp0"
python run.py %*
if errorlevel 1 (
    echo.
    echo Something went wrong. Make sure Python is installed from python.org
    echo and that you checked "Add Python to PATH" during installation.
    pause
)
