@echo off
rem For developers only: rebuild the UI after changing files in "frontend".
cd /d "%~dp0frontend"
call npm install
call npm run build
pause
