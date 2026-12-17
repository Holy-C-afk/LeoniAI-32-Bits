@echo off
REM A LANCER SUR LE POSTE USINE (Windows 32 bits, sans internet), une seule fois.
REM Installe Python 3.12 32 bits si besoin, puis les bibliotheques depuis le dossier paquets\
REM (prepare sur le PC perso par preparer_cle_usb.bat), et cree le raccourci sur le bureau.
cd /d %~dp0..
set PYVER=3.12.10
set PY=

call :chercher_python
if not defined PY (
  echo [1/3] Installation de Python %PYVER% 32 bits ...
  if not exist "paquets\python-%PYVER%.exe" (
    echo ERREUR : paquets\python-%PYVER%.exe introuvable. Refaites la cle avec preparer_cle_usb.bat.
    pause
    exit /b 1
  )
  start /wait "" "paquets\python-%PYVER%.exe" /passive InstallAllUsers=0 PrependPath=1 Include_test=0
  call :chercher_python
) else (
  echo [1/3] Python 3.12 deja installe.
)
if not defined PY (
  echo ERREUR : Python ne s'est pas installe. Lancez paquets\python-%PYVER%.exe a la main,
  echo cochez "Add python.exe to PATH", puis relancez ce fichier.
  pause
  exit /b 1
)

echo [2/3] Installation des bibliotheques (sans internet) ...
if not exist .venv\Scripts\python.exe %PY% -m venv .venv
.venv\Scripts\python.exe -m pip install --no-index --find-links paquets --upgrade pip
.venv\Scripts\python.exe -m pip install --no-index --find-links paquets -r requirements_poste32.txt
if errorlevel 1 (
  echo ERREUR pendant l'installation des bibliotheques.
  pause
  exit /b 1
)

echo Bibliotheques Visual C++ (msvcp140.dll, necessaire a numpy) ...
if exist "paquets\vc_redist.x86.exe" start /wait "" "paquets\vc_redist.x86.exe" /install /quiet /norestart
REM Secours si Visual C++ ne s'installe pas : copie de msvcp140.dll (fourni avec PyQt5) a cote des modules
set QTBIN=.venv\Lib\site-packages\PyQt5\Qt5\bin
for %%D in (".venv\Lib\site-packages\numpy\_core" ".venv\Lib\site-packages\numpy\fft" ".venv\Lib\site-packages") do (
  if exist "%QTBIN%\msvcp140.dll" if not exist "%%~D\msvcp140.dll" copy /y "%QTBIN%\msvcp140*.dll" "%%~D\" >nul
)
.venv\Scripts\python.exe -c "import numpy, cv2; print('numpy', numpy.__version__, '- opencv', cv2.__version__, ': OK')"
if errorlevel 1 (
  echo ERREUR : numpy ou opencv ne demarre pas. Lancez autres_lanceurs\diagnostic.bat et envoyez diagnostic.txt.
  pause
  exit /b 1
)

echo [3/3] Raccourci "Controle aiguilles" sur le bureau ...
powershell -NoProfile -Command "$w=New-Object -ComObject WScript.Shell; $l=$w.CreateShortcut([Environment]::GetFolderPath('Desktop')+'\Controle aiguilles.lnk'); $l.TargetPath='%CD%\POSTE_CONTROLE.bat'; $l.WorkingDirectory='%CD%'; $l.IconLocation='%CD%\interface\icone.ico,0'; $l.Save()"

echo Imprimante TSC TTP-244 Pro ...
if exist pilotes\tsc\TSC.inf call "%CD%\autres_lanceurs\installer_imprimante.bat"
cd /d %~dp0..

echo.
echo Installation terminee.
echo Fermez MicroCapture Plus, puis lancez le raccourci "Controle aiguilles" sur le bureau.
pause
exit /b 0

:chercher_python
for %%P in ("%LocalAppData%\Programs\Python\Python312-32\python.exe" "%LocalAppData%\Programs\Python\Python312\python.exe" "%ProgramFiles%\Python312-32\python.exe" "%ProgramFiles%\Python312\python.exe") do (
  if not defined PY if exist %%P set PY=%%P
)
exit /b 0
