@echo off
title PhisGuard Web Server
cd /d "S:\Phisgaurd Project"

echo ===================================================
echo             Starting PhisGuard Web Server
echo ===================================================
echo.
echo URL: http://localhost:5000
echo.

python cli.py serve --port 5000

if %errorlevel% neq 0 (
    echo.
    echo [ERROR] Server stopped with an error code: %errorlevel%
    pause
)
