@echo off
echo ============================================
echo  Digital FTE - AI Employee Startup
echo ============================================
echo.

:: Check if PM2 is installed
where pm2 >nul 2>&1
if %errorlevel% neq 0 (
    echo [ERROR] PM2 is not installed.
    echo Install with: npm install -g pm2
    echo.
    pause
    exit /b 1
)

:: Start all processes
echo [*] Starting all AI Employee processes...
cd /d "C:\Digital-FTE-Vault"
pm2 start ecosystem.config.js

echo.
echo [*] Current status:
pm2 status


echo.
echo ============================================
echo  AI Employee is running!
echo  Use 'pm2 logs' to view output
echo  Use 'pm2 stop all' to stop
echo  Use 'pm2 restart all' to restart
echo ============================================
pause
