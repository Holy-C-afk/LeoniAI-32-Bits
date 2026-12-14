@echo off
REM LANCEUR OFFICIEL : interface du poste de contrôle avec la caméra IDS (fermez uEye Cockpit avant)
cd /d %~dp0
call .venv\Scripts\activate.bat
python -m interface
if errorlevel 1 pause
