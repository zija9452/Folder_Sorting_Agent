@echo off
title Folder Sorter
rem Double-click this file to start the app. Keep this window open while you use it.
cd /d "%~dp0backend"

where uv >nul 2>nul
if errorlevel 1 (
    if exist "%USERPROFILE%\.local\bin\uv.exe" (
        set "PATH=%USERPROFILE%\.local\bin;%PATH%"
    ) else (
        echo First run: installing uv ^(needs internet, one time only^)...
        powershell -NoProfile -ExecutionPolicy ByPass -Command "irm https://astral.sh/uv/install.ps1 | iex"
        set "PATH=%USERPROFILE%\.local\bin;%PATH%"
    )
)

uv run --frozen python -m sorter.server
echo.
echo Folder Sorter has stopped.
pause
