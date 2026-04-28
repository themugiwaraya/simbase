@echo off
title Step 2 - Run Bot
color 0A

echo ========================================
echo   STEP 2: Connecting Bot to Edge
echo ========================================
echo.

cd /d "%~dp0"

echo Starting bot connection...
echo.

python connect_to_edge.py

echo.

pause