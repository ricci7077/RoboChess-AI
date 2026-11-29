@echo off
setlocal
cd /d "%~dp0"
if exist ".local\stockfish\stockfish\stockfish-windows-x86-64-universal.exe" (
  set "ROBOCHESS_STOCKFISH=%~dp0.local\stockfish\stockfish\stockfish-windows-x86-64-universal.exe"
)
if exist "distribuzione.json" goto portable
if exist ".venv\Scripts\pythonw.exe" (
  start "" "%~dp0.venv\Scripts\pythonw.exe" -B -m robochess
  exit /b 0
)
echo Ambiente di sviluppo assente. Seguire le istruzioni in README.md.
pause
exit /b 1

:portable
if exist ".local\portable-ready.sha256" if exist ".local\python\pythonw.exe" (
  fc.exe /b ".local\portable-ready.sha256" "distribuzione.sha256" >nul 2>&1
  if not errorlevel 1 goto launch
)
powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\portable_windows.ps1"
if errorlevel 1 (
  pause
  exit /b 1
)

:launch
set "ROBOCHESS_STOCKFISH=%~dp0.local\stockfish\stockfish\stockfish-windows-x86-64-universal.exe"
start "" "%~dp0.local\python\pythonw.exe" -I -B -m robochess
