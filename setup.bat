@echo off
setlocal
chcp 65001 > nul
title Setup - Doodle Blade: Christmas Boss Battle

cd /d "%~dp0"

echo ============================================================
echo   DOODLE BLADE: CHRISTMAS BOSS BATTLE - FIRST-TIME SETUP
echo ============================================================
echo.

REM Prefer py -3.11 / py -3.10 / py -3.12 (MediaPipe 0.10.20 requires Python 3.9-3.12)
set "PY_CMD="
where py >nul 2>nul
if %errorlevel%==0 (
    py -3.11 --version >nul 2>nul && set "PY_CMD=py -3.11"
    if not defined PY_CMD (py -3.12 --version >nul 2>nul && set "PY_CMD=py -3.12")
    if not defined PY_CMD (py -3.10 --version >nul 2>nul && set "PY_CMD=py -3.10")
)
if not defined PY_CMD (
    where python >nul 2>nul
    if %errorlevel%==0 (
        set "PY_CMD=python"
    )
)

if not defined PY_CMD (
    echo [ERROR] ไม่พบ Python ในเครื่องนี้!
    echo กรุณาติดตั้ง Python 3.11 (64-bit) จาก https://www.python.org/downloads/
    echo และติ๊กถูก "Add python.exe to PATH" ตอนติดตั้ง แล้วรัน setup.bat ใหม่อีกครั้ง
    echo.
    pause
    exit /b 1
)

echo [1/3] ใช้ Python: %PY_CMD%
%PY_CMD% --version
echo.

if not exist ".venv\Scripts\python.exe" (
    echo [2/3] กำลังสร้าง Virtual Environment (.venv)...
    %PY_CMD% -m venv .venv
    if %errorlevel% neq 0 (
        echo [ERROR] สร้าง .venv ไม่สำเร็จ กรุณาตรวจสอบการติดตั้ง Python
        pause
        exit /b 1
    )
) else (
    echo [2/3] พบ .venv แล้ว ข้ามขั้นตอนสร้างใหม่
)

echo.
echo [3/3] กำลังติดตั้งไลบรารีจาก requirements.txt...
".venv\Scripts\python.exe" -m pip install --upgrade pip
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if %errorlevel% neq 0 (
    echo.
    echo [ERROR] ติดตั้งไลบรารีไม่สำเร็จ!
    echo หมายเหตุ: MediaPipe 0.10.20 รองรับ Python 3.9 - 3.12 (ยังไม่รองรับ Python 3.13+)
    pause
    exit /b 1
)

echo.
echo ============================================================
echo   ติดตั้งเสร็จสมบูรณ์! ดับเบิลคลิก run_game.bat เพื่อเริ่มเกมได้เลย
echo ============================================================
echo.
if "%~1"=="--nopause" exit /b 0
pause
exit /b 0
