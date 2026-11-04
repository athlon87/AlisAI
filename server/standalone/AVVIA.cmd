@echo off
chcp 65001 >nul
cd /d "%~dp0"
if not exist "python\python.exe" (
  echo.
  echo   Prima devi installare AlisAI: fai doppio clic su INSTALLA.cmd
  echo.
  pause
  exit /b 1
)
set ALISAI_CONFIG=%~dp0config.yaml
title AlisAI (lascia aperta questa finestra: e' il suo cuore)
"python\python.exe" -m alisai.avvia
if errorlevel 1 pause
