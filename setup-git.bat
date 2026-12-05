@echo off
setlocal enabledelayedexpansion
cd /d "%~dp0"

where git >nul 2>nul
if errorlevel 1 (
    echo.
    echo [ERROR] Git is not installed or not on PATH.
    echo Download it from: https://git-scm.com/download/win
    echo Then restart this script.
    echo.
    pause
    exit /b 1
)

echo.
echo === EZDELETE - Git setup ===
echo.

git rev-parse --is-inside-work-tree >nul 2>nul
if errorlevel 1 (
    echo [1/5] Initializing repository...
    git init
) else (
    echo [1/5] Repository already initialized - skipping.
)

git config user.name >nul 2>nul
if errorlevel 1 (
    echo.
    echo Git needs your identity for the commit.
    set /p gname="Your Git name: "
    set /p gemail="Your Git email: "
    git config user.name "!gname!"
    git config user.email "!gemail!"
)

echo.
echo [2/5] Staging files...
git add .

echo.
echo [3/5] Creating initial commit...
git commit -m "Initial commit - EZDELETE crystal glass edition"

echo.
echo [4/5] Setting up remote...
set /p repo="GitHub repo URL (e.g. https://github.com/YOUR-NAME/EZDELETE.git), or press Enter to skip: "
if not "%repo%"=="" (
    git remote remove origin 2>nul
    git remote add origin %repo%
    git branch -M main
) else (
    echo Skipped remote setup - you can add it later with:
    echo   git remote add origin YOUR-URL
)

echo.
echo [5/5] Pushing...
if not "%repo%"=="" (
    git push -u origin main
) else (
    echo Skipped push.
)

echo.
echo === Done ===
echo.
pause
