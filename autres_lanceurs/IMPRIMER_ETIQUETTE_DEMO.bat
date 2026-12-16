@echo off
REM Imprime UNE etiquette de DEMONSTRATION (sans scan, sans controle) sur l imprimante de station.yaml
cd /d %~dp0..
if exist .venv\Scripts\activate.bat call .venv\Scripts\activate.bat
python -m interface.demo_etiquette
if errorlevel 1 (pause) else (timeout /t 4)
