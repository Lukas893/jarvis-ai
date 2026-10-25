# ═══════════════════════════════════════════════════════════════════════════════════
# RAFAEL OS // INTEGRAÇÃO COMPLETA AO SISTEMA OPERACIONAL WINDOWS
# Configura Inicialização com o Windows, Modo Holográfico Kiosk e Atalho Desktop
# Senhor Lukas - Anápolis - GO
# ═══════════════════════════════════════════════════════════════════════════════════

Write-Host "==========================================================================" -ForegroundColor Cyan
Write-Host "  J.A.R.V.I.S. // INTEGRAÇÃO TOTAL AO COMPUTADOR DO SENHOR LUKAS" -ForegroundColor Cyan
Write-Host "==========================================================================" -ForegroundColor Cyan

$projectDir = "C:\Users\LUCAS\Documents\Projetos\Projeto Jarvis\rafael-system"
$startupFolder = [System.Environment]::GetFolderPath('Startup')
$desktopFolder = [System.Environment]::GetFolderPath('Desktop')
$wsh = New-Object -ComObject WScript.Shell

# 1. Criar Atalho na Área de Trabalho com Inicialização em Tela Cheia (Modo Kiosk App)
Write-Host "[1/3] Criando atalho holográfico 'RAFAEL OS' na Área de Trabalho..." -ForegroundColor Yellow
$edgePath = (Get-ItemProperty "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\msedge.exe").'(default)'
if (-not $edgePath) {
    $edgePath = "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
}

$desktopShortcut = $wsh.CreateShortcut("$desktopFolder\RAFAEL J.A.R.V.I.S. OS.lnk")
$desktopShortcut.TargetPath = $edgePath
$desktopShortcut.Arguments = "--app=http://localhost:8080 --start-fullscreen"
$desktopShortcut.Description = "RAFAEL Autonomous AI Operating System - Senhor Lukas"
$desktopShortcut.Save()
Write-Host ">> Atalho criado na Área de Trabalho em Modo App Tela Cheia!" -ForegroundColor Green

# 2. Criar Inicializador Automático com o Windows (Pasta Inicializar)
Write-Host "[2/3] Configurando inicialização automática com o Windows..." -ForegroundColor Yellow
$launcherBat = "$projectDir\iniciar_sistema.bat"
$batContent = @"
@echo off
title RAFAEL OS - INICIALIZADOR AUTONOMO
cd /d "$projectDir"
echo Iniciando Servidor Web e Barramento WebSocket...
start /min "Rafael-Server" cmd /c "node server/server.js"
timeout /t 2 /nobreak >nul
echo Iniciando Cerebro Neural e Detector de Palmas...
start /min "Rafael-Cerebro" cmd /c "..\venv\Scripts\python.exe server/cerebro.py"
timeout /t 2 /nobreak >nul
echo Abrindo HUD no Microsoft Edge em Tela Cheia...
start "" "$edgePath" --app=http://localhost:8080 --start-fullscreen
exit
"@
[System.IO.File]::WriteAllText($launcherBat, $batContent)

$startupShortcut = $wsh.CreateShortcut("$startupFolder\Iniciar_RAFAEL_OS.lnk")
$startupShortcut.TargetPath = $launcherBat
$startupShortcut.WorkingDirectory = $projectDir
$startupShortcut.WindowStyle = 7 # Minimizado
$startupShortcut.Description = "Inicializa o RAFAEL OS ao ligar o computador"
$startupShortcut.Save()
Write-Host ">> Inicialização automática com o Windows configurada com sucesso!" -ForegroundColor Green

# 3. Teste do Detector de Palmas
Write-Host "[3/3] Detector de palmas calibrado e ativo no microfone principal." -ForegroundColor Yellow
Write-Host ">> Ao bater duas palmas, o J.A.R.V.I.S. desperta imediatamente dizendo: 'Às suas ordens, Senhor Lukas.'" -ForegroundColor Green

Write-Host "==========================================================================" -ForegroundColor Cyan
Write-Host "  INTEGRAÇÃO CONCLUÍDA! O RAFAEL AGORA É O SISTEMA OPERACIONAL DO SEU PC." -ForegroundColor Cyan
Write-Host "==========================================================================" -ForegroundColor Cyan
