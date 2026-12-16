@echo off
rem Opens Friday in its own window. Starts the background app first if it is not running
rem (tray icon near the clock + floating orb; right-click either for options).
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" goto :setup
if not exist ".venv\Scripts\friday.exe" goto :setup
start "" ".venv\Scripts\pythonw.exe" -m friday.friday_desktop --open
exit /b %errorlevel%

:setup
echo Run "Setup Friday.cmd" first to install Friday.
pause
exit /b 1
