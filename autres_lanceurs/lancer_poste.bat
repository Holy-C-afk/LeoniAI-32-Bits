@echo off
REM Lance le poste de contrôle (fermez uEye Cockpit avant)
cd /d %~dp0..
call .venv\Scripts\activate.bat
python -m aiguilles.station
pause
