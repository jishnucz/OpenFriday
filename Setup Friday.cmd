@echo off
rem One-time setup for Open Friday on Windows. Safe to run again (it only adds what's missing).
rem Installs the Python packages (uv), the HUD's web packages (Node.js) and the offline model (Ollama).
cd /d "%~dp0"
setlocal

where uv >nul 2>nul
if errorlevel 1 (
  echo Installing uv, the Python package manager...
  powershell -NoProfile -ExecutionPolicy Bypass -Command "irm https://astral.sh/uv/install.ps1 | iex"
  set "PATH=%USERPROFILE%\.local\bin;%PATH%"
)

echo.
echo [1/3] Python packages (a few minutes the first time)...
uv sync --extra desktop --extra voice --extra friday-desktop --extra browser
if errorlevel 1 goto :fail

echo.
echo [2/3] HUD web packages...
where npm >nul 2>nul
if errorlevel 1 (
  echo   Node.js not found. Install the current Node.js 22 LTS, version 22.22 or newer, from https://nodejs.org, then run this again.
  goto :fail
)
rem The HUD's packages need Node 22.22 or newer, as frontend\package.json "engines" says.
node -e "const [a,b]=process.versions.node.split('.').map(Number);process.exit(a>22||(a===22&&b>=22)?0:1)"
if errorlevel 1 goto :old_node
pushd frontend
call npm install --no-fund --no-audit
if errorlevel 1 (
  popd
  goto :fail
)
popd

echo.
echo [3/3] Offline model...
where ollama >nul 2>nul
if errorlevel 1 (
  echo   Ollama not found. Direct commands will work. Install Ollama for local chat.
) else (
  call :model
)

echo.
echo Python setup complete. Double-click "Start Friday.cmd".
echo For optional cloud chat, see "Cloud models" in README.md.
pause
exit /b 0

:model
set "MODEL=%OMNIROUTE_LOCAL_FALLBACK%"
if not defined MODEL (
  for /f "delims=" %%M in ('.venv\Scripts\python.exe -c "from friday.server.friday_models import ollama_url, select_model; print(select_model(ollama_url()))"') do set "MODEL=%%M"
)
if not defined MODEL set "MODEL=qwen3.5:2b"
ollama show "%MODEL%" >nul 2>nul
if not errorlevel 1 (
  echo   Using installed model %MODEL%.
  exit /b 0
)
ollama pull "%MODEL%"
if errorlevel 1 echo   Model download failed. Start Ollama and retry setup to enable local chat.
exit /b 0

:old_node
for /f "delims=" %%V in ('node -v') do set "NODE_VERSION=%%V"
echo   This PC has Node.js %NODE_VERSION%, but the HUD needs Node.js 22.22 or newer.
echo   Install the current Node.js 22 LTS from https://nodejs.org, then run this again.
goto :fail

:fail
echo.
echo Setup stopped because of the error above.
pause
exit /b 1
