@echo off
REM Installe le pilote de l'imprimante TSC TTP-244 Pro (dossier pilotes\tsc), sans internet.
REM Windows demande les droits administrateur : repondez "Oui".
cd /d %~dp0..
fltmc >nul 2>&1
if not errorlevel 1 goto admin
if "%~1"=="admin" goto refus
echo Droits administrateur necessaires : repondez "Oui" a la question de Windows.
powershell -NoProfile -Command "Start-Process -FilePath '%~f0' -ArgumentList 'admin' -Verb RunAs -Wait"
if errorlevel 1 goto refus
exit /b 0
:admin
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0installer_imprimante.ps1"
pause
exit /b 0
:refus
echo.
echo Imprimante NON installee : il faut un compte administrateur.
echo Relancez plus tard autres_lanceurs\installer_imprimante.bat
pause
exit /b 1
