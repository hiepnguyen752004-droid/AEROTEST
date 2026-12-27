@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo AeroTest: project Python environment is missing.
  echo Follow the Python environment setup instructions in README.md, then try again.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" -m aerotest.launcher %*
if errorlevel 1 (
  echo See the startup error above and README.md for setup instructions.
  pause
  exit /b 1
)
