@echo off
REM Installation (une seule fois) : crée un environnement Python isolé et installe les dépendances
cd /d %~dp0..
python -m venv .venv
call .venv\Scripts\activate.bat
python -m pip install --upgrade pip
pip install -r requirements.txt
echo.
echo Installation terminee.
pause
