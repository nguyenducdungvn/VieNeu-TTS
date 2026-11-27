@echo off
chcp 65001 >nul
title VieNeu-TTS - Luu giong cua toi
cd /d "%~dp0\.."
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
set PYTHONUTF8=1
set "MAU=%~1"
if "%MAU%"=="" set /p "MAU=Keo file ghi am giong mau (5-10 giay) vao day roi Enter: "
set "MAU=%MAU:"=%"
set "TEN=Giong cua toi"
set /p "TEN=Dat ten giong (Enter = Giong cua toi): "
uv run vieneu-kichban --giong-mau "%MAU%" --ten-giong "%TEN%"
echo.
echo Neu thay "Da luu giong" la xong. Gio keo file kich ban tha vao 3-DOC-KICH-BAN.bat
pause
