@echo off
setlocal
python -I -X utf8 "%~dp0pack.py" %*
set "rc=%errorlevel%"
pause
exit /b %rc%
