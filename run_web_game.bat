@echo off
setlocal
chcp 65001 > nul
title Doodle Blade: Pixel Arcade Web Launcher

echo ========================================================
echo   DOODLE BLADE: CHRISTMAS PIXEL ARCADE (WEB + MEDIAPIPE)
echo ========================================================
echo [*] Starting Python CV + Web Server...
start "" http://127.0.0.1:5500

if exist "..\.venv\Scripts\python.exe" (
    "..\.venv\Scripts\python.exe" backend\server.py
) else (
    python backend\server.py
)
if %errorlevel% neq 0 pause
