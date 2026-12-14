@echo off
cd /d "%~dp0"
if exist "D:\ZCANPRO\python38\python.exe" if exist "vendor\pyqt32\PyQt5" (
    set "PYTHONPATH=%~dp0vendor\pyqt32;%PYTHONPATH%"
    "D:\ZCANPRO\python38\python.exe" main.py
) else (
    python main.py
)
if errorlevel 1 pause

