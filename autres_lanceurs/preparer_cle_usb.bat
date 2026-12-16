@echo off
REM A LANCER SUR LE PC PERSO (avec internet).
REM Prepare le dossier cle_usb\LeoniMl_32bits pour le POSTE USINE (Windows 32 bits, sans internet) :
REM le programme, le modele en ONNX, Python 3.12 32 bits et les bibliotheques 32 bits.
REM Ensuite : copier le dossier cle_usb\LeoniMl_32bits sur la cle USB.
cd /d %~dp0..
set SORTIE=%CD%\cle_usb\LeoniMl_32bits
set PYVER=3.12.10
if not exist models\best.pt (
  echo ERREUR : models\best.pt est absent.
  pause
  exit /b 1
)
if exist "%SORTIE%" rmdir /s /q "%SORTIE%"

echo.
echo [1/4] Export du modele en ONNX (models\best.onnx) ...
.venv\Scripts\python.exe scripts\exporter_onnx.py
if errorlevel 1 goto erreur

echo [2/4] Copie du programme vers %SORTIE% ...
robocopy . "%SORTIE%" /E /NFL /NDL /NJH /NJS /NP ^
  /XD .* resultats resultats_essai presentation_direction captures_interface dataset colab pre_annotation rapport_modele sauvegardes ^
      captures_interface cle_usb __pycache__ runs paquets outils_onnx ^
      demo essai_photos scripts tests MPR validation ^
  /XF *.lnk *.md *.pt requirements_poste.txt requirements.txt .gitignore .gitkeep entrainement_log.txt ^
      TEST_SANS_CAMERA.bat demo.bat demo_interface.bat installer.bat lancer_poste.bat preparer_cle_usb.bat preparer_cle_usb_64.bat installer_hors_ligne_64.bat
if errorlevel 8 goto erreur

echo [3/4] Telechargement des bibliotheques 32 bits ...
.venv\Scripts\python.exe -m pip download -r requirements_poste32.txt pip --only-binary=:all: ^
  --platform win32 --python-version 3.12 -d "%SORTIE%\paquets"
if errorlevel 1 goto erreur

echo [4/4] Telechargement de Python %PYVER% 32 bits ...
curl -L -o "%SORTIE%\paquets\python-%PYVER%.exe" https://www.python.org/ftp/python/%PYVER%/python-%PYVER%.exe
if errorlevel 1 goto erreur

echo Telechargement de Visual C++ 2015-2022 x86 (necessaire a numpy) ...
curl -L -o "%SORTIE%\paquets\vc_redist.x86.exe" https://aka.ms/vs/17/release/vc_redist.x86.exe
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
