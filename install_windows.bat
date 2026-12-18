@echo off
setlocal
cd /d "%~dp0"
echo ================================================
echo SDL Campaign Manager - Windows setup
echo ================================================
where py >nul 2>nul
if errorlevel 1 (
    echo ERROR: Python launcher 'py' was not found.
    echo Install Python 3.11 or newer and enable the Python launcher.
    pause
    exit /b 1
)
if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment...
    py -3 -m venv .venv
    if errorlevel 1 goto :error
)
echo Installing / updating Python dependencies...
".venv\Scripts\python.exe" -m pip install --upgrade pip
if errorlevel 1 goto :error
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto :error
if not exist "logs" mkdir logs
echo.
echo Setup completed.
echo Next: configure config\app_config.yaml and config\options.yaml.
echo Then run start_background.ps1 or configure Windows Task Scheduler.
pause
exit /b 0
:error
echo.
echo Setup failed. Check the error messages above.
pause
exit /b 1
