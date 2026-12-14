@echo off
REM A LANCER SUR LE PC PERSO (avec internet).
REM Prepare le dossier cle_usb\LeoniMl : le programme, le modele, Python 3.14 et toutes
REM les bibliotheques, pour installer le poste usine SANS internet.
REM Ensuite : copier le dossier cle_usb\LeoniMl sur la cle USB.
cd /d %~dp0..
set SORTIE=%CD%\cle_usb\LeoniMl
set PYVER=3.14.4
if not exist models\best.pt (
  echo ATTENTION : models\best.pt est absent, le poste ne pourra pas detecter les aiguilles.
  pause
)
echo.
echo [1/4] Copie du programme vers %SORTIE% ...
robocopy . "%SORTIE%" /E /NFL /NDL /NJH /NJS /NP ^
  /XD .* resultats resultats_essai dataset colab pre_annotation rapport_modele sauvegardes ^
      captures_interface cle_usb __pycache__ runs paquets ^
  /XF *.lnk *.md yolov8n-pose.pt
if errorlevel 8 goto erreur

echo [2/4] Liste exacte des bibliotheques de ce PC (requirements_poste.txt) ...
.venv\Scripts\python.exe -m pip freeze > "%SORTIE%\requirements_poste.txt"
if errorlevel 1 goto erreur

echo [3/4] Telechargement des bibliotheques (environ 1 Go, patience) ...
.venv\Scripts\python.exe -m pip wheel -r "%SORTIE%\requirements_poste.txt" -w "%SORTIE%\paquets"
if errorlevel 1 goto erreur
.venv\Scripts\python.exe -m pip download pip setuptools wheel -d "%SORTIE%\paquets"

echo [4/4] Telechargement de Python %PYVER% ...
if not exist "%SORTIE%\paquets\python-%PYVER%-amd64.exe" (
  curl -L -o "%SORTIE%\paquets\python-%PYVER%-amd64.exe" https://www.python.org/ftp/python/%PYVER%/python-%PYVER%-amd64.exe
  if errorlevel 1 goto erreur
)
echo.
echo Termine. Copiez le dossier  %SORTIE%  sur la cle USB.
echo Au poste : collez-le dans C:\  puis double-cliquez  autres_lanceurs\installer_hors_ligne.bat
pause
exit /b 0

:erreur
echo.
echo ERREUR pendant la preparation : verifiez la connexion internet puis relancez.
pause
exit /b 1
