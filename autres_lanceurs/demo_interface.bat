@echo off
REM Démo de l'interface sans caméra ni modèle : rejoue demo\images avec les points de démo
cd /d %~dp0..
call .venv\Scripts\activate.bat
python -m interface --simulation demo\images --points demo\points_demo.json --reference DEMO
if errorlevel 1 pause
