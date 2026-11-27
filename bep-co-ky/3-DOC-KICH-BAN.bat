@echo off
chcp 65001 >nul
title VieNeu-TTS - Doc kich ban
cd /d "%~dp0\.."
set PYTHONUTF8=1
set HF_HUB_OFFLINE=1
set "PYTHONPATH=%CD%\src"
set "PY=%CD%\.venv\Scripts\python.exe"
if not exist "%PY%" (
  echo Chua cai dat. Chay 1-CAI-DAT.bat truoc.
  pause
  exit /b 1
)
set "KB=%~1"
if "%KB%"=="" set /p "KB=Keo file kich ban (.txt) vao day roi Enter: "
set "KB=%KB:"=%"
set "CH="
set /p "CH=Doc chuong nao? (vd 1 hoac 2-4; Enter = tat ca): "
set "GIONG=Giong cua toi"
set /p "GIONG=Ten giong (Enter = Giong cua toi): "
"%PY%" -m apps.kich_ban "%KB%" --chuong "%CH%" --giong "%GIONG%" --tu-dien "bep-co-ky\tu-dien-phat-am.txt" --mp3-tat-ca
echo.
echo Ket qua nam trong thu muc giong-doc canh file kich ban.
pause
