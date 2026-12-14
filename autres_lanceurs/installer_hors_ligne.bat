@echo off
REM A LANCER SUR LE POSTE USINE (sans internet), une seule fois.
REM Installe Python si besoin, puis les bibliotheques depuis le dossier paquets\
REM (prepare sur le PC perso par preparer_cle_usb.bat), et cree le raccourci sur le bureau.
cd /d %~dp0..
set PYVER=3.14.4
set PY=

if exist "%LocalAppData%\Programs\Python\Python314\python.exe" set PY="%LocalAppData%\Programs\Python\Python314\python.exe"
if not defined PY if exist "%ProgramFiles%\Python314\python.exe" set PY="%ProgramFiles%\Python314\python.exe"
if not defined PY (
  echo [1/3] Installation de Python %PYVER% ...
  if not exist "paquets\python-%PYVER%-amd64.exe" (
    echo ERREUR : paquets\python-%PYVER%-amd64.exe introuvable. Refaites la cle avec preparer_cle_usb.bat.
    pause
    exit /b 1
  )
  start /wait "" "paquets\python-%PYVER%-amd64.exe" /quiet InstallAllUsers=0 PrependPath=1 Include_test=0
  set PY="%LocalAppData%\Programs\Python\Python314\python.exe"
) else (
  echo [1/3] Python deja installe.
)
if not exist %PY% (
  echo ERREUR : Python ne s'est pas installe. Lancez paquets\python-%PYVER%-amd64.exe a la main
  echo puis relancez ce fichier.
  pause
  exit /b 1
)

echo [2/3] Installation des bibliotheques (sans internet) ...
if not exist .venv\Scripts\python.exe %PY% -m venv .venv
.venv\Scripts\python.exe -m pip install --no-index --find-links paquets --upgrade pip
.venv\Scripts\python.exe -m pip install --no-index --find-links paquets -r requirements_poste.txt
if errorlevel 1 (
  echo ERREUR pendant l'installation des bibliotheques.
  pause
  exit /b 1
)

echo [3/3] Raccourci "Controle aiguilles" sur le bureau ...
powershell -NoProfile -Command "$w=New-Object -ComObject WScript.Shell; $l=$w.CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Controle aiguilles.lnk'); $l.TargetPath='%CD%\POSTE_CONTROLE.bat'; $l.WorkingDirectory='%CD%'; $l.IconLocation='%CD%\interface\icone.ico,0'; $l.Save()"

echo.
echo Installation terminee.
echo Verifiez la camera dans config\station.yaml (type: webcam si la camera marche avec MicroCapture Plus),
echo fermez MicroCapture Plus, puis lancez le raccourci "Controle aiguilles" sur le bureau.
pause
