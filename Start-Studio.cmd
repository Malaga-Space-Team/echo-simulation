@echo off
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
  ".venv\Scripts\python.exe" -B -m studio.display
) else (
  python -B -m studio.display
)
if errorlevel 1 pause
