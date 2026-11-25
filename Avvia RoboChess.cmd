@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\pythonw.exe" (
  echo Ambiente virtuale assente. Seguire Installazione in README.md.
  pause
  exit /b 1
)
start "" ".venv\Scripts\pythonw.exe" -m robochess
