@echo off
title Step 1 - Open Edge for Bot
color 0A

echo ========================================
echo   STEP 1: Opening Edge with Debugging
echo ========================================
echo.

REM Close all Edge windows first
echo Closing existing Edge windows...
taskkill /F /IM msedge.exe 2>nul
timeout /t 2 /nobreak >nul

echo.
echo Opening Edge...
echo.

REM Open Edge with debugging on port 9222
start "" "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --remote-debugging-port=9222 "https://simbase.allgate.kz"

echo.
echo ========================================
echo   Edge is now open!
echo ========================================
echo.
echo NEXT STEPS:
echo 1. Login to Simba in the Edge window
echo 2. After login, run: 2_RUN_BOT.bat
echo.
echo Keep this window open while bot is running.
echo.
pause