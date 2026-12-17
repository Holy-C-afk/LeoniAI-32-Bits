@echo off
REM Imprime le QR d'un superviseur sur l'imprimante d'etiquettes du poste.
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set "SCRIPT=%~dp0imprimer_qr_superviseur.py"
if not exist "%SCRIPT%" set "SCRIPT=%~dp0..\scripts\imprimer_qr_superviseur.py"
set "APPLI="
for %%D in ("%~dp0.." "C:\LeoniMl_64-Bits" "C:\LeoniMl_32bits") do (
    if not defined APPLI if exist "%%~fD\.venv\Scripts\python.exe" set "APPLI=%%~fD"
)
if not defined APPLI (
    echo Application introuvable dans C:\LeoniMl_64-Bits.
    pause
    exit /b 1
)
"%APPLI%\.venv\Scripts\python.exe" "%SCRIPT%" "%APPLI%"
if errorlevel 1 (pause) else (timeout /t 6 >nul)
