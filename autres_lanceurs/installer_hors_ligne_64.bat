@echo off
REM A LANCER SUR UN PC WINDOWS 64 BITS SANS INTERNET, une seule fois.
REM Installe Python 64 bits si besoin, puis les bibliotheques (dont PyTorch) depuis paquets\
cd /d %~dp0..
set PYVER=3.14.4
set PY=

call :chercher_python
if not defined PY (
  echo [1/3] Installation de Python %PYVER% 64 bits ...
  start /wait "" "paquets\python-%PYVER%-amd64.exe" /passive InstallAllUsers=0 PrependPath=1 Include_test=0
  call :chercher_python
) else (
  echo [1/3] Python 3.14 deja installe.
)
if not defined PY (
  echo ERREUR : Python ne s'est pas installe. Lancez paquets\python-%PYVER%-amd64.exe a la main,
  echo puis relancez ce fichier.
  pause
  exit /b 1
)

echo Visual C++ (necessaire a PyTorch) ...
if exist "paquets\vc_redist.x64.exe" start /wait "" "paquets\vc_redist.x64.exe" /install /quiet /norestart

echo [2/3] Installation des bibliotheques (sans internet, quelques minutes) ...
if not exist .venv\Scripts\python.exe "%PY%" -m venv .venv
.venv\Scripts\python.exe -m pip install --no-index --find-links paquets -r requirements.txt
if errorlevel 1 (
  echo ERREUR pendant l'installation des bibliotheques.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -c "import torch, ultralytics, cv2; print('PyTorch', torch.__version__, ': OK')"
if errorlevel 1 (
  echo ERREUR : PyTorch ne demarre pas.
  pause
  exit /b 1
)

echo [3/3] Raccourci "Controle aiguilles" sur le bureau ...
powershell -NoProfile -Command "$w=New-Object -ComObject WScript.Shell; $l=$w.CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Controle aiguilles.lnk'); $l.TargetPath='%CD%\POSTE_CONTROLE.bat'; $l.WorkingDirectory='%CD%'; $l.IconLocation='%CD%\interface\icone.ico,0'; $l.Save()"

echo Imprimante TSC TTP-244 Pro ...
if exist pilotes\tsc\TSC.inf call "%CD%\autres_lanceurs\installer_imprimante.bat"
cd /d %~dp0..

echo.
echo Installation terminee. Lancez le raccourci "Controle aiguilles" sur le bureau.
pause
exit /b 0

:chercher_python
for %%P in ("%LocalAppData%\Programs\Python\Python314\python.exe" "%ProgramFiles%\Python314\python.exe") do (
  if not defined PY if exist %%P set PY=%%~P
)
exit /b 0
