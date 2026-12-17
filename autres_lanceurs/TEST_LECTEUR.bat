@echo off
REM TEST DU LECTEUR : scanner l etiquette, puis controle des 6 connecteurs SANS AUCUNE IMPRESSION
cd /d %~dp0..
if exist .venv\Scripts\activate.bat call .venv\Scripts\activate.bat
python -m interface.test_lecteur
if errorlevel 1 pause
