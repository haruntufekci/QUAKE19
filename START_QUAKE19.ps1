# QUAKE19 — tek komutla baslatma (Gorev 034)
# Kullanim:  powershell -ExecutionPolicy Bypass -File START_QUAKE19.ps1 [-NoBrowser]
# Sistem geneli execution policy degistirilmez; yalnizca bu cagri icin bypass.
param([switch]$NoBrowser)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location $root
$logDir = Join-Path $root 'logs'
if (-not (Test-Path $logDir)) { New-Item -ItemType Directory -Path $logDir -Force | Out-Null }
$log = Join-Path $logDir 'start_log.txt'
function Note($msg) {
    $line = "$([DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ssZ')) $msg"
    Add-Content -Path $log -Value $line -Encoding UTF8
    Write-Host $msg
}
$python = Join-Path $root '.venv\Scripts\python.exe'
if (-not (Test-Path $python)) { Note "HATA: Python ortami bulunamadi: $python"; exit 1 }
$port = 8719
$url = "http://127.0.0.1:$port/"
$listening = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
if ($listening) {
    # Uygulama zaten calisiyor: tarayiciyi ac, hata verme.
    if (-not $NoBrowser) {
        Note "QUAKE19 zaten calisiyor (PID $($listening[0].OwningProcess)); tarayici aciliyor."
        Start-Process $url
    } else {
        Note "QUAKE19 zaten calisiyor (PID $($listening[0].OwningProcess))."
    }
    exit 0
}
Note "QUAKE19 baslatiliyor: $url"
Start-Process -FilePath $python -ArgumentList '-m','uvicorn','app:app','--host','127.0.0.1','--port',"$port" -WorkingDirectory $root -WindowStyle Hidden
$ok = $false
for ($i = 0; $i -lt 60; $i++) {
    Start-Sleep -Seconds 1
    try {
        $r = Invoke-WebRequest -Uri "http://127.0.0.1:$port/api/status" -TimeoutSec 2 -UseBasicParsing
        if ($r.StatusCode -eq 200) { $ok = $true; break }
    } catch { }
}
if ($ok) {
    Note "Hazir: $url"
    if (-not $NoBrowser) { Start-Process $url }
} else {
    Note "UYARI: API 60 sn icinde yanit vermedi. Sunucu logunu kontrol edin."
    exit 1
}
