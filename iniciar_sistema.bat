@echo off
title RAFAEL OS - INICIALIZADOR AUTONOMO
cd /d "C:\Users\LUCAS\Documents\Projetos\Projeto Jarvis\rafael-system"
echo Iniciando Servidor Web e Barramento WebSocket...
start /min "Rafael-Server" cmd /c "node server/server.js"
timeout /t 2 /nobreak >nul
echo Iniciando Cerebro Neural e Detector de Palmas...
start /min "Rafael-Cerebro" cmd /c "..\venv\Scripts\python.exe server/cerebro.py"
timeout /t 2 /nobreak >nul
echo Abrindo HUD no Microsoft Edge em Tela Cheia...
start "" "C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe" --app=http://localhost:8080 --start-fullscreen
exit