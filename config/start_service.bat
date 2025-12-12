@echo off
REM Odoo Hardware Service Startup Script for Windows
REM This batch file starts the Odoo POS Hardware Service with proper configuration
REM
REM Usage: Run this batch file from Task Scheduler or manually
REM Installation: Copy to C:\Program Files\Odoo\Hardware\
REM
REM Version: 1.0.0
REM Platform: Windows 10/11

echo ========================================
echo  Odoo POS Hardware Service
echo  Starting...
echo ========================================

REM Set the configuration file path
set ODOO_HARDWARE_CONFIG=C:\Program Files\Odoo\Hardware\config\config.json

REM Change to the service directory
cd /d "C:\Program Files\Odoo\Hardware"

REM Log startup time
echo [%date% %time%] Service starting >> logs\service.log

REM Main service loop with auto-restart
:loop
echo.
echo [%date% %time%] Starting Odoo Hardware Service...
echo [%date% %time%] Config: %ODOO_HARDWARE_CONFIG%
echo [%date% %time%] Working Directory: %CD%
echo.

REM Run the Python service and capture output
python.exe odoo_hardware_service.py >> logs\service.log 2>&1

REM Check exit code
if %ERRORLEVEL% EQU 0 (
    echo [%date% %time%] Service stopped normally >> logs\service.log
) else (
    echo [%date% %time%] Service crashed with error code: %ERRORLEVEL% >> logs\service.log
)

REM Wait 10 seconds before restarting
echo [%date% %time%] Service will restart in 10 seconds... >> logs\service.log
echo Service stopped. Restarting in 10 seconds...
timeout /t 10 /nobreak > nul

REM Restart the service
goto loop
