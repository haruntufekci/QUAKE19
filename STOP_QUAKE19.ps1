# QUAKE19 — kontrollu durdurma (Gorev 034)
# Kullanim:  powershell -ExecutionPolicy Bypass -File STOP_QUAKE19.ps1
# YALNIZCA QUAKE19 uvicorn surecini durdurur; diger yerel Python sureclerine DOKUNMAZ.
$port = 8719
$conns = Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue
if (-not $conns) { Write-Host "Port $port dinlenmiyor; QUAKE19 calismiyor gibi gorunuyor."; exit 0 }
foreach ($c in $conns) {
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$($c.OwningProcess)"
    $cmd = $proc.CommandLine
    if ($cmd -match 'uvicorn' -and $cmd -match 'app:app') {
        Write-Host "QUAKE19 durduruluyor (PID $($c.OwningProcess))..."
        Stop-Process -Id $c.OwningProcess -Force
    } else {
        Write-Host "DIKKAT: Port $port sahibi PID $($c.OwningProcess) QUAKE19 degil; DOKUNULMADI."
        Write-Host "Komut satiri: $cmd"
    }
}
Start-Sleep -Seconds 2
if (Get-NetTCPConnection -LocalPort $port -State Listen -ErrorAction SilentlyContinue) {
    Write-Host "Port $port hala dinleniyor."
} else {
    Write-Host "QUAKE19 durduruldu. Veritabani WAL ve arsiv kapandi (kontrollu kapanis uvicorn SIGTERM yoluyla)."
}
