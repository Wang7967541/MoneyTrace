@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"

set "PORT=8552"
set "IP="
for /f "usebackq delims=" %%i in (`powershell -NoProfile -Command "(Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias 'WLAN').IPAddress"`) do if not defined IP set "IP=%%i"

echo ==================================================
echo   MoneyTrace - Phone Access
echo ==================================================
if defined IP (
    echo   Phone URL: http://%IP%:%PORT%
) else (
    echo   Could not detect WLAN IP. Run ipconfig to check.
)
echo.
echo   Keep this window open while using the phone.
echo   Press Ctrl+C or close this window to stop.
echo ==================================================
echo.

netstat -ano | findstr ":%PORT%" | findstr "LISTENING" >nul
if not errorlevel 1 (
    echo   Service is already running on port %PORT%.
    echo   Open the URL above on your phone.
    echo.
    pause
    exit /b 0
)

if not exist ".venv\Scripts\flet.exe" (
    echo   Error: .venv\Scripts\flet.exe not found.
    echo   Run: pip install "flet[all]"
    pause
    exit /b 1
)

".venv\Scripts\flet.exe" run --web --host 0.0.0.0 --port %PORT% ui/app.py

echo.
echo   Service stopped.
pause