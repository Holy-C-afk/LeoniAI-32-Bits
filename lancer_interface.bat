@echo off
REM Interface du poste de contrôle (fermez uEye Cockpit avant)
cd /d %~dp0
call .venv\Scripts\activate.bat
python -m interface
if errorlevel 1 pause
