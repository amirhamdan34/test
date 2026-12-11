@echo off
cd /d "%~dp0"
set "AUTO_PY=%~dp0.venv\Scripts\python.exe"
if not exist "%AUTO_PY%" (
  powershell.exe -NoProfile -ExecutionPolicy Bypass -File "%~dp0Kurulum.ps1"
  if errorlevel 1 (pause & exit /b 1)
  set "AUTO_PY=%~dp0.venv\Scripts\python.exe"
)
"%AUTO_PY%" pc\app.py
if errorlevel 1 pause
