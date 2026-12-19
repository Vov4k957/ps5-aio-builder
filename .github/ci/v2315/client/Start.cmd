@echo off
setlocal
python -B "%~dp0sweep.py" --run
set "rc=%errorlevel%"
echo Exit code %rc%
pause
exit /b %rc%
