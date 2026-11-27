@echo off
chcp 65001 >nul
title Bep Co Ky - Giong Doc
cd /d "%~dp0"
set PYTHONUTF8=1
echo === Bep Co Ky - Giong Doc ===
echo Giu cua so nay mo trong luc dung ung dung. Dong cua so = tat ung dung.
echo.

rem 1) Co san Python tren may (py launcher)?
py -3 -c "import sys; sys.exit(0 if sys.version_info >= (3, 9) else 1)" >nul 2>nul
if not errorlevel 1 (
  py -3 app.py
  goto ketthuc
)

rem 2) Khong co thi dung uv (tu cai Python rieng, khong dung toi he thong)
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
where uv >nul 2>nul
if errorlevel 1 (
  echo Lan dau: dang cai cong cu uv ^(can mang, khoang 30 MB^)...
  powershell -NoProfile -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
)
where uv >nul 2>nul
if errorlevel 1 (
  echo Khong cai duoc uv. Kiem tra mang roi chay lai file nay.
  pause
  exit /b 1
)
uv run --no-project --python 3.11 app.py

:ketthuc
if errorlevel 1 (
  echo.
  echo Ung dung dung voi loi o tren. Chup man hinh gui Claude neu can.
  pause
)
