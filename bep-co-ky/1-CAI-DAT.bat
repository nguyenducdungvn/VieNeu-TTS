@echo off
chcp 65001 >nul
title VieNeu-TTS - Cai dat (tai tung phan nho)
cd /d "%~dp0"
echo === Cai dat de doc OFFLINE - tai tung phan nho, hop voi mang yeu ===
echo Dut mang thi file tu tai tiep. Dong cua so roi chay lai cung khong mat phan da tai.
echo.
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0cai-dat-tung-phan.ps1" %*
if errorlevel 1 (
  echo.
  echo Chua xong. Bam phim bat ky de dong, roi chay lai file nay de tai tiep.
  pause
  exit /b 1
)
echo Buoc tiep theo: keo file ghi am giong cua ban tha vao 2-LUU-GIONG-CUA-TOI.bat
echo (hoac dung ung dung: giong-doc-app\CHAY-UNG-DUNG.bat)
pause
