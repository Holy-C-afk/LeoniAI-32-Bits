@echo off
REM Liste les imprimantes installees dans Windows (nom, pilote, port). Resultat aussi dans imprimantes.txt
cd /d %~dp0..
powershell -NoProfile -Command "Get-CimInstance Win32_Printer | Select-Object Name,DriverName,PortName,WorkOffline | Format-Table -AutoSize | Out-String -Width 200" > imprimantes.txt
type imprimantes.txt
pause
