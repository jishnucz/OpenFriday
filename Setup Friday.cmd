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
  echo   Node.js not found. Install Node.js 22+ from https://nodejs.org for the HUD, then run this again.
  goto :fail
) else (
  pushd frontend
  rem engine-strict off: the HUD builds fine on Node 22.19 although package.json asks for 22.22
  call npm install --no-fund --no-audit --engine-strict=false
  if errorlevel 1 (
    popd
    goto :fail
  )
  popd
)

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
echo For optional cloud chat, follow README steps 3 to 5.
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

:fail
echo.
echo Setup stopped because of the error above.
pause
exit /b 1
