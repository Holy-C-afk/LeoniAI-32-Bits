@echo off
REM TEST SANS CAMERA (PC perso)
REM Essai de l'interface sur le PC perso, sans caméra : les photos du dossier essai_photos\
REM sont "posées" sous la caméra une par une (8 s chacune), avec le vrai modèle models\best.pt.
REM Les résultats vont dans resultats_essai\ (le journal de production resultats\ n'est pas touché).
REM Pour tester d'autres photos : copiez-les dans essai_photos\.
cd /d %~dp0
call .venv\Scripts\activate.bat
python -m interface --simulation essai_photos --pause 8 --essai --reference defaut --matricule ESSAI --fenetre
if errorlevel 1 pause
