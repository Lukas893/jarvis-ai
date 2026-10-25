# ═══════════════════════════════════════════════════════════════════════════════════
# RAFAEL OS v28.0 ULTRA // SUPER ATUALIZACAO AUTOMATICA (EXTRAI ZIP + REINICIA TUDO)
# Senhor Lukas - Anápolis - GO
# ═══════════════════════════════════════════════════════════════════════════════════

$ErrorActionPreference = "SilentlyContinue"
$projDir = "C:\Users\LUCAS\Documents\Projetos\Projeto Jarvis\rafael-system"
if (-not (Test-Path $projDir)) {
    $projDir = $PSScriptRoot
}
Set-Location $projDir

Write-Host "==========================================================================" -ForegroundColor Cyan
Write-Host "  RAFAEL OS v28.0 ULTRA // APLICANDO PACOTE DE ATUALIZACAO COMPLETA" -ForegroundColor Cyan
Write-Host "==========================================================================" -ForegroundColor Cyan

# 1. Encerrar instancias antigas para liberar portas 8080 e 8765
Write-Host "[1/6] Encerrando processos antigos (node / cerebro.py)..." -ForegroundColor Yellow
Stop-Process -Name node -Force -ErrorAction SilentlyContinue
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*cerebro.py*" } | ForEach-Object { Stop-Process -Id $_.ProcessId -Force -ErrorAction SilentlyContinue }

# 2. Localizar automaticamente o rafael_display1_upgrade.zip mais recente em Downloads e extrair!
$dlDir = Join-Path $env:USERPROFILE "Downloads"
$latestZip = Get-ChildItem -Path $dlDir -Filter "rafael_display1_upgrade*.zip" | Sort-Object LastWriteTime -Descending | Select-Object -First 1
if ($latestZip) {
    Write-Host "[2/6] Extraindo pacote mais recente: $($latestZip.Name)..." -ForegroundColor Green
    Expand-Archive -Path $latestZip.FullName -DestinationPath $projDir -Force
} else {
    Write-Host "[2/6] Nenhum zip novo em Downloads (usando arquivos ja extraidos na pasta)..." -ForegroundColor Yellow
}

# 3. Desbloquear todos os arquivos (Remove bloqueio de seguranca do Windows)
Write-Host "[3/6] Desbloqueando scripts e modulos (Unblock-File)..." -ForegroundColor Yellow
Get-ChildItem -Path $projDir -Recurse | Unblock-File -ErrorAction SilentlyContinue
Remove-Item "server\evolutions\evo_2026*.py" -Force -ErrorAction SilentlyContinue

# 4. Localizar Python do ambiente virtual
$py = "..\venv\Scripts\python.exe"
if (-not (Test-Path $py)) {
    if (Test-Path "venv\Scripts\python.exe") { $py = "venv\Scripts\python.exe" }
    else { $py = "python" }
}

Write-Host "[4/6] Verificando dependencias e voz neural Microsoft Antonio..." -ForegroundColor Yellow
& $py -m pip install --upgrade edge-tts httpx websockets 2>$null

# 5. Iniciar Servidor Node.js (Porta 8080) e Cerebro Python v28.0 ULTRA
Write-Host "[5/6] Iniciando Servidor Full-Stack (8080) e Cerebro Gemini ReAct v28.0..." -ForegroundColor Yellow
Start-Process powershell -ArgumentList "-NoExit", "-Command", "Set-Location '$projDir'; node server/server.js"
Start-Sleep -Seconds 2

$supervisorCmd = @"
Set-Location '$projDir'
`$host.UI.RawUI.WindowTitle = 'RAFAEL OS v28.0 ULTRA // CEREBRO COGNITIVO GEMINI ReAct'
`$env:RAFAEL_SUPERVISOR_LOOP = '1'
`$bootArg = '--verify-pending-evolutions'
while (`$true) {
    & '$py' server/cerebro.py `$bootArg
    if (`$LASTEXITCODE -eq 42) {
        Start-Sleep -Seconds 1.2
        `$bootArg = '--restarted-from-evolution'
        continue
    }
    break
}
"@
Start-Process powershell -ArgumentList "-NoExit", "-Command", $supervisorCmd

# 6. Abrir Cockpit Principal, Paramount+ 4K, Gods Eye OSIRIS e Modo Desenvolvedor
Write-Host "[6/6] Abrindo Cockpit RAFAEL OS v28.0 ULTRA no navegador..." -ForegroundColor Green
Start-Process msedge "http://localhost:8080"

Write-Host "==========================================================================" -ForegroundColor Cyan
Write-Host "  RAFAEL OS v28.0 ULTRA ATIVO! (Paramount+ 4K + Gods Eye + Modo Dev + 12 Videos)" -ForegroundColor Cyan
Write-Host "==========================================================================" -ForegroundColor Cyan
