@echo off
setlocal
set "ROOT=%~dp0"
set "PYTHONW=%ROOT%.venv\Scripts\pythonw.exe"

if exist "%PYTHONW%" (
    cd /d "%ROOT%"
    start "" "%PYTHONW%" -m apps.desktop.app
    exit /b 0
)

echo Could not find .venv\Scripts\pythonw.exe in "%ROOT%".
echo Create the virtual environment first, then re-run this launcher.
pause
exit /b 1
