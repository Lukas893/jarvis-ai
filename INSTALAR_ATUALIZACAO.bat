@echo off
chcp 65001 >nul
echo ===========================================================================
echo   RAFAEL OS v18.0 // INSTALADOR AUTOMATICO DE ATUALIZACAO
echo ===========================================================================
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0atualizar_sistema.ps1"
