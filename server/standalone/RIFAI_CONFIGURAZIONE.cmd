@echo off
cd /d "%~dp0"
del /q dati\utente.json 2>nul
echo Alla prossima apertura di AlisAI ricomparira la procedura guidata.
pause
