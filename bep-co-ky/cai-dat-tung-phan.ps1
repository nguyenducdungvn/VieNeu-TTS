# Cai dat VieNeu-TTS de doc OFFLINE - tai TUNG PHAN NHO, hop voi mang yeu.
#
#  Buoc 1: tai goi thu vien Python (17 phan x 4 MB) tu GitHub. Moi phan tai tiep
#          duoc khi dut mang, kiem tra ma SHA-256, sai thi tai lai rieng phan do.
#  Buoc 2: tao moi truong Python (.venv) va cai thu vien tu goi vua tai - KHONG can mang.
#  Buoc 3: tai mo hinh giong noi (~1 GB) tung file, tai tiep khi dut, tu thu lai.
#
#  Chay lai bao nhieu lan cung duoc: phan nao xong roi thi bo qua.
param([switch]$Int8)

$ErrorActionPreference = 'Stop'
$ProgressPreference = 'SilentlyContinue'
$Here = $PSScriptRoot
$Root = Split-Path -Parent $Here
$BaseRoot = 'https://raw.githubusercontent.com/nguyenducdungvn/VieNeu-TTS/goi-cai-dat/phan'
$Dl = Join-Path $Here 'tai-ve'
$Whl = Join-Path $Here 'wheels'
$Py = Join-Path $Root '.venv\Scripts\python.exe'
$PackVer = 'v2'   # doi khi goi thu vien tren nhanh goi-cai-dat thay doi
$Base = "$BaseRoot/$PackVer"   # moi phien ban goi mot thu muc rieng (tranh CDN tra ban cu)
New-Item -ItemType Directory -Force -Path $Dl, $Whl | Out-Null
$env:PATH = "$env:USERPROFILE\.local\bin;$env:PATH"
$env:UV_HTTP_TIMEOUT = '300'
$env:UV_CONCURRENT_DOWNLOADS = '1'
$env:PYTHONUTF8 = '1'

function Say($m) { Write-Host $m }

function Get-Small($url, $file) {
  for ($try = 1; $try -le 60; $try++) {
    & curl.exe -sS -L --connect-timeout 30 --max-time 120 -o $file $url
    if ($LASTEXITCODE -eq 0 -and (Test-Path $file) -and (Get-Item $file).Length -gt 0) { return }
    Say "    mang chap chon, thu lai lan $try sau 5 giay..."; Start-Sleep 5
  }
  throw "Khong tai duoc $url"
}

function Get-Part($url, $file, [long]$size, $sha) {
  for ($try = 1; $try -le 200; $try++) {
    if (Test-Path $file) {
      $len = (Get-Item $file).Length
      if ($len -eq $size) {
        if ((Get-FileHash $file -Algorithm SHA256).Hash.ToLower() -eq $sha) { return $true }
        Say "    phan nay bi hong, tai lai tu dau..."; Remove-Item $file -Force
      } elseif ($len -gt $size) { Remove-Item $file -Force }
    }
    & curl.exe -sS -L -C - --connect-timeout 30 --speed-limit 300 --speed-time 60 -o $file $url
    if ($LASTEXITCODE -ne 0) {
      $have = 0; if (Test-Path $file) { $have = (Get-Item $file).Length }
      Say ("    dut mang (da co {0:N1}/{1:N1} MB), tai tiep lan {2} sau 5 giay..." -f ($have / 1MB), ($size / 1MB), $try)
      Start-Sleep 5
    }
  }
  throw "Khong tai duoc $url sau 200 lan"
}

try {
  # ---------------- Buoc 1: goi thu vien ----------------
  $marker = Join-Path $Whl 'yeu-cau-toi-thieu.txt'
  $okFile = Join-Path $Whl "goi-$PackVer.ok"
  if (Test-Path $okFile) {
    Say '== Buoc 1/3: goi thu vien da co san, bo qua =='
  } else {
    Say '== Buoc 1/3: tai goi thu vien Python, tung phan 4 MB =='
    Get-Small "$Base/manifest.txt" (Join-Path $Dl 'manifest.txt')
    Get-Small "$Base/tong.txt" (Join-Path $Dl 'tong.txt')
    $parts = Get-Content (Join-Path $Dl 'manifest.txt') | Where-Object { $_.Trim() } | ForEach-Object {
      $a = $_.Trim() -split ' '; [pscustomobject]@{ Name = $a[0]; Size = [long]$a[1]; Sha = $a[2] } }
    $i = 0
    foreach ($p in $parts) {
      $i++
      Say ("[{0}/{1}] {2} ({3:N1} MB)" -f $i, $parts.Count, $p.Name, ($p.Size / 1MB))
      [void](Get-Part "$Base/$($p.Name)" (Join-Path $Dl $p.Name) $p.Size $p.Sha)
    }
    Say 'Ghep cac phan lai...'
    $zip = Join-Path $Dl 'goi-thu-vien.zip'
    $out = [IO.File]::Create($zip)
    foreach ($p in $parts) { $b = [IO.File]::ReadAllBytes((Join-Path $Dl $p.Name)); $out.Write($b, 0, $b.Length) }
    $out.Close()
    $want = ((Get-Content (Join-Path $Dl 'tong.txt')) -split ' ')[2].Trim()
    if ((Get-FileHash $zip -Algorithm SHA256).Hash.ToLower() -ne $want) { throw 'Goi ghep lai bi sai ma - chay lai file cai dat.' }
    if (Test-Path $Whl) { Get-ChildItem $Whl -File | Remove-Item -Force }
    Expand-Archive -Force -Path $zip -DestinationPath $Whl
    Remove-Item $zip -Force
    Set-Content -Path $okFile -Value $PackVer
    Say 'Buoc 1 xong: da co du goi thu vien.'
  }

  # ---------------- Buoc 2: moi truong Python ----------------
  Say '== Buoc 2/3: tao moi truong Python va cai thu vien (khong can mang) =='
  if (-not (Get-Command uv -ErrorAction SilentlyContinue)) {
    Say 'Chua co uv - dang cai uv (can mang, khoang 15 MB)...'
    for ($try = 1; $try -le 10 -and -not (Get-Command uv -ErrorAction SilentlyContinue); $try++) {
      try { powershell -NoProfile -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex" } catch { Start-Sleep 5 }
      $env:PATH = "$env:USERPROFILE\.local\bin;$env:PATH"
    }
    if (-not (Get-Command uv -ErrorAction SilentlyContinue)) { throw 'Khong cai duoc uv.' }
  }
  if (Test-Path $Py) {
    $ver = & $Py -c "import sys; print('%d.%d' % sys.version_info[:2])"
    if ($ver -ne '3.12') { Say "Moi truong cu dung Python $ver, tao lai cho Python 3.12..."; Remove-Item -Recurse -Force (Join-Path $Root '.venv') }
  }
  if (-not (Test-Path $Py)) {
    for ($try = 1; $try -le 20 -and -not (Test-Path $Py); $try++) {
      & uv venv (Join-Path $Root '.venv') --python 3.12
      if (-not (Test-Path $Py)) { Say "    chua tao duoc (lan $try), thu lai sau 10 giay..."; Start-Sleep 10 }
    }
    if (-not (Test-Path $Py)) { throw 'Khong tao duoc moi truong Python 3.12.' }
  }
  & uv pip install --python $Py --no-index --find-links $Whl -r $marker
  if ($LASTEXITCODE -ne 0) { Remove-Item $okFile -Force -ErrorAction SilentlyContinue; throw 'Cai thu vien loi.' }
  Say 'Buoc 2 xong.'

  # ---------------- Buoc 3: mo hinh ----------------
  Say '== Buoc 3/3: tai mo hinh giong noi (~1 GB), tung file, tai tiep khi dut =='
  $args3 = @((Join-Path $Here 'tai_mo_hinh.py')); if ($Int8) { $args3 += '--int8' }
  & $Py @args3
  if ($LASTEXITCODE -ne 0) { throw 'Mo hinh chua tai xong - chay lai file cai dat de tai tiep.' }

  # ---------------- Kiem tra ----------------
  Say '== Kiem tra: nap mo hinh khong can mang =='
  $env:PYTHONPATH = Join-Path $Root 'src'
  $env:HF_HUB_OFFLINE = '1'
  Push-Location $Root
  & $Py -m apps.kich_ban --danh-sach-giong
  $ok = $LASTEXITCODE
  Pop-Location
  if ($ok -ne 0) { throw 'Nap mo hinh loi - chup man hinh gui Claude.' }
  Say ''
  Say 'XONG! Da cai dat che do OFFLINE. Tu gio doc giong khong can mang.'
  exit 0
} catch {
  Say ''
  Say ("LOI: " + $_.Exception.Message)
  Say 'Mang yeu thi cu chay lai - phan da tai duoc giu lai, chi tai tiep phan con thieu.'
  exit 1
}
