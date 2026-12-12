@echo off
title Radar de Carreira
cd /d "%~dp0"
where py >nul 2>nul
if errorlevel 1 (
    python app.py --abrir
) else (
    py -3 app.py --abrir
)
if errorlevel 1 pause
