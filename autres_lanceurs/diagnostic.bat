@echo off
REM Diagnostic du poste : processeur, Windows, DLL Visual C++, demarrage de numpy / opencv / PyQt5.
REM Le resultat est ecrit dans diagnostic.txt (a envoyer si le programme ne demarre pas).
cd /d %~dp0..
set SORTIE=%CD%\diagnostic.txt
(
  echo ===== Diagnostic %DATE% %TIME% =====
  echo --- Windows
  ver
  echo PROCESSOR_ARCHITECTURE=%PROCESSOR_ARCHITECTURE% %PROCESSOR_ARCHITEW6432%
  echo --- Processeur
  powershell -NoProfile -Command "Get-CimInstance Win32_Processor | Select-Object Name,Architecture,NumberOfCores | Format-List"
  echo --- DLL Visual C++ dans Windows
  for %%F in (msvcp140.dll vcruntime140.dll) do (
    if exist "%SystemRoot%\System32\%%F" (echo %%F : System32 OK) else (echo %%F : ABSENTE de System32)
    if exist "%SystemRoot%\SysWOW64\%%F" echo %%F : SysWOW64 OK
  )
  echo --- Python
  if exist .venv\Scripts\python.exe (
    .venv\Scripts\python.exe -c "import sys, struct, platform; print(sys.version); print(struct.calcsize('P')*8, 'bits'); print(platform.processor())"
    for %%M in (numpy cv2 PyQt5.QtWidgets yaml zxingcpp openpyxl PIL) do (
      .venv\Scripts\python.exe -c "import %%M; print('%%M : OK')" 2>&1
    )
  ) else (
    echo .venv absent : lancez d'abord autres_lanceurs\installer_hors_ligne.bat
  )
) > "%SORTIE%" 2>&1
type "%SORTIE%"
echo.
echo Resultat enregistre dans %SORTIE%
pause
