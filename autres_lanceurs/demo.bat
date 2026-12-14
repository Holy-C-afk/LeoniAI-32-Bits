@echo off
REM Démo sans caméra ni modèle : contrôle de la photo de démo, résultat dans resultats\
cd /d %~dp0..
call .venv\Scripts\activate.bat
python -m aiguilles.station --simulation demo\images --reference DEMO --points demo\points_demo.json --une-fois
pause
