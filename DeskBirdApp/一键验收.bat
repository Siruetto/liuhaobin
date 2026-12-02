@echo off
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0verify_alpha.ps1"
set EXIT_CODE=%ERRORLEVEL%
if not "%EXIT_CODE%"=="0" echo Verification failed with exit code %EXIT_CODE%.
pause
exit /b %EXIT_CODE%
