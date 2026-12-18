@echo off
setlocal
chcp 65001 > nul
title Doodle Blade: Christmas Boss Battle

cd /d "%~dp0"

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" main.py
) else if exist "..\.venv\Scripts\python.exe" (
    "..\.venv\Scripts\python.exe" main.py
) else (
    echo ไม่พบสภาพแวดล้อมเกม (.venv) กำลังรัน setup.bat อัตโนมัติครั้งแรก...
    call setup.bat --nopause
    if %errorlevel% neq 0 exit /b %errorlevel%
    ".venv\Scripts\python.exe" main.py
)

if %errorlevel% neq 0 pause
