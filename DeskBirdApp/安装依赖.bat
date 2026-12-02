@echo off
python -m pip install -r "%~dp0requirements.txt"
set EXIT_CODE=%ERRORLEVEL%
if not "%EXIT_CODE%"=="0" echo Dependency installation failed with exit code %EXIT_CODE%.
pause
exit /b %EXIT_CODE%
