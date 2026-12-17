@echo off
REM A LANCER SUR LE PC PERSO (avec internet).
REM Prepare le dossier cle_usb\LeoniMl_64-Bits pour un PC Windows 64 bits SANS internet :
REM le programme, le modele PyTorch (best.pt), Python 64 bits et les bibliotheques (dont PyTorch).
cd /d %~dp0..
set SORTIE=%CD%\cle_usb\LeoniMl_64-Bits
set PYVER=3.14.4
if not exist models\best.pt (
  echo ERREUR : models\best.pt est absent.
  pause
  exit /b 1
)

echo [1/4] Copie du programme vers %SORTIE% ...
robocopy . "%SORTIE%" /E /NFL /NDL /NJH /NJS /NP ^
  /XD .* resultats resultats_essai presentation_direction captures_interface dataset cle_usb __pycache__ runs paquets outils_onnx MPR validation sauvegardes scripts tests demo colab essai_photos pre_annotation rapport_modele ^
  /XF *.lnk *.onnx diagnostic.txt entrainement_log.txt installer_hors_ligne.bat preparer_cle_usb.bat preparer_cle_usb_64.bat ^
      *.md .gitignore .gitkeep yolov8n-pose.pt requirements_poste32.txt TEST_SANS_CAMERA.bat demo.bat demo_interface.bat installer.bat lancer_poste.bat
if errorlevel 8 goto erreur
copy /y autres_lanceurs\installer_hors_ligne_64.bat "%SORTIE%\autres_lanceurs\installer_hors_ligne.bat" >nul
del "%SORTIE%\autres_lanceurs\installer_hors_ligne_64.bat" 2>nul

echo [2/4] Bibliotheques 64 bits, dont PyTorch ...
.venv\Scripts\python.exe -m pip wheel pyueye --no-deps -w "%SORTIE%\paquets"
if errorlevel 1 goto erreur
.venv\Scripts\python.exe -m pip download -r requirements.txt pip --find-links "%SORTIE%\paquets" --only-binary=:all: -d "%SORTIE%\paquets"
if errorlevel 1 goto erreur

echo [3/4] Python %PYVER% 64 bits ...
curl -f -L -o "%SORTIE%\paquets\python-%PYVER%-amd64.exe" https://www.python.org/ftp/python/%PYVER%/python-%PYVER%-amd64.exe
if errorlevel 1 goto erreur

echo [4/4] Visual C++ 2015-2022 x64 ...
curl -f -L -o "%SORTIE%\paquets\vc_redist.x64.exe" https://aka.ms/vs/17/release/vc_redist.x64.exe
if errorlevel 1 goto erreur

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
