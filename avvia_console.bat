@echo off
cd /d "%~dp0"
".venv\Scripts\python.exe" -m alisai --testo %*
pause
