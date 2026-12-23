@echo off
title Anlagenstempler
cd /d "%~dp0"

rem Die Pakete liegen bewusst in einem kurzen Pfad ausserhalb von OneDrive und
rem AppData: Windows erlaubt meist nur 260 Zeichen, und Python aus dem
rem Microsoft Store leitet AppData in einen sehr langen Ordner um.
set "UMG=%USERPROFILE%\.anlagenstempler"
set "VPY=%UMG%\Scripts\python.exe"

"%VPY%" -c "import pymupdf, PIL, PySide6.QtWidgets" >nul 2>&1
if not errorlevel 1 goto start

set "PY=python"
%PY% --version >nul 2>&1
if not errorlevel 1 goto einrichten
set "PY=py"
%PY% --version >nul 2>&1
if not errorlevel 1 goto einrichten
echo FEHLER: Python nicht gefunden.
echo Bitte Python 3.10 oder neuer von https://www.python.org installieren
echo und dabei "Add python.exe to PATH" ankreuzen.
pause
exit /b 1

:einrichten
echo Erster Start auf diesem Computer: Das Programm wird eingerichtet.
echo Das dauert einige Minuten, bitte warten ...
%PY% -m venv --clear "%UMG%"
if errorlevel 1 goto fehler
"%VPY%" -m pip install --disable-pip-version-check -r requirements.txt
if errorlevel 1 goto fehler
"%VPY%" -c "import pymupdf, PIL, PySide6.QtWidgets"
if errorlevel 1 goto fehler

:start
echo Anlagenstempler laeuft. Dieses Fenster bitte geoeffnet lassen.
"%VPY%" anlagenstempler.py %*
if errorlevel 1 pause
exit /b

:fehler
echo.
echo FEHLER: Einrichtung fehlgeschlagen. Der Grund steht in den Zeilen darueber.
pause
exit /b 1
