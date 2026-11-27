@echo off
chcp 65001 >nul
title VieNeu-TTS - Cai dat
cd /d "%~dp0\.."
echo === Cai dat cong cu doc kich ban (lan dau mat 5-15 phut) ===
where uv >nul 2>nul
if errorlevel 1 (
  echo Dang cai uv...
  powershell -NoProfile -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"
)
set "PATH=%USERPROFILE%\.local\bin;%PATH%"
uv sync
if errorlevel 1 goto loi
echo Dang tai mo hinh giong noi (khoang 1 GB, chi tai mot lan)...
set PYTHONUTF8=1
uv run vieneu-kichban --danh-sach-giong
if errorlevel 1 goto loi
echo.
echo XONG. Buoc tiep theo: keo file ghi am giong cua ban tha vao 2-LUU-GIONG-CUA-TOI.bat
pause
exit /b 0
:loi
echo Co loi khi cai dat. Chup man hinh nay gui Claude.
pause
exit /b 1
