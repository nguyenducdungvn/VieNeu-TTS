@echo off
chcp 65001 >nul
title VieNeu-TTS - Luu giong cua toi
cd /d "%~dp0\.."
set PYTHONUTF8=1
set "PYTHONPATH=%CD%\src"
set "PY=%CD%\.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Chua cai dat. Chay 1-CAI-DAT.bat truoc.
  pause
  exit /b 1
)
set "MAU=%~1"
if "%MAU%"=="" set /p "MAU=Keo file ghi am giong mau (5-10 giay) vao day roi Enter: "
set "MAU=%MAU:"=%"
set "TEN=Giong cua toi"
set /p "TEN=Dat ten giong (Enter = Giong cua toi): "
"%PY%" -m apps.kich_ban --giong-mau "%MAU%" --ten-giong "%TEN%"
echo.
echo Neu thay "Da luu giong" la xong. Gio keo file kich ban tha vao 3-DOC-KICH-BAN.bat
pause
