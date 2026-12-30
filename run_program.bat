@echo off
setlocal
cd /d "%~dp0"

set "PY="
if exist "C:\Python313\python.exe" set "PY=C:\Python313\python.exe"
if not defined PY if exist "C:\Python312\python.exe" set "PY=C:\Python312\python.exe"
if not defined PY set "PY=python"

"%PY%" "%~dp0reflux_panda3d.py" %*
if errorlevel 1 (
    echo.
    echo The game failed to start.
    pause
)
