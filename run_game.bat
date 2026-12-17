@echo off
setlocal
chcp 65001 > nul
title Doodle Blade: Christmas Boss Battle (Beta)

if exist "..\.venv\Scripts\python.exe" (
    "..\.venv\Scripts\python.exe" main.py
) else if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" main.py
) else (
    python main.py
)
if %errorlevel% neq 0 pause
