@echo off
setlocal
set "runtime=%LOCALAPPDATA%\Comfy-Desktop\ComfyUI-Installs\H3-Dual\ComfyUI\.venv\Scripts\python.exe"
if not exist "%runtime%" (
  echo H3-Dual environment unavailable. Check Comfy Desktop installation. 1>&2
  exit /b 2
)
"%runtime%" -E -s -B -X utf8 "%~dp0scripts\comfy.py" %*
exit /b %errorlevel%
