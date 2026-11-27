@echo off
chcp 65001 >nul
title VieNeu-TTS - Doc kich ban
cd /d "%~dp0\.."
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
set PYTHONUTF8=1
set "KB=%~1"
if "%KB%"=="" set /p "KB=Keo file kich ban (.txt) vao day roi Enter: "
set "KB=%KB:"=%"
set "CH="
set /p "CH=Doc chuong nao? (vd 1 hoac 2-4; Enter = tat ca): "
set "GIONG=Giong cua toi"
set /p "GIONG=Ten giong (Enter = Giong cua toi): "
uv run vieneu-kichban "%KB%" --chuong "%CH%" --giong "%GIONG%" --tu-dien "bep-co-ky\tu-dien-phat-am.txt"
echo.
echo Ket qua nam trong thu muc giong-doc canh file kich ban.
pause
