@echo off
title Anlagenstempler
cd /d "%~dp0"

set PY=python
%PY% --version >nul 2>&1
if errorlevel 1 set PY=py
%PY% --version >nul 2>&1
if errorlevel 1 (
    echo FEHLER: Python nicht gefunden.
    echo Bitte Python 3.10 oder neuer von https://www.python.org installieren
    echo und dabei "Add python.exe to PATH" ankreuzen.
    pause
    exit /b 1
)

%PY% -c "import pymupdf, PIL, PySide6.QtWidgets" >nul 2>&1
if errorlevel 1 (
    echo Erster Start: Benoetigte Pakete werden installiert, bitte warten ...
    %PY% -m pip install -r requirements.txt
    if errorlevel 1 (
        echo.
        echo FEHLER: Installation fehlgeschlagen. Internetverbindung pruefen.
        pause
        exit /b 1
    )
)

echo Anlagenstempler laeuft. Dieses Fenster bitte geoeffnet lassen.
%PY% anlagenstempler.py %*
if errorlevel 1 pause
