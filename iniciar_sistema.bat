@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
title RAFAEL OS 1.0.8 - INICIALIZADOR AUTONOMO (COCKPIT 8080 + GODS EYE VIEW 4173)
cd /d "C:\Users\LUCAS\Documents\Projetos\Projeto Jarvis\rafael-system"
echo Iniciando Servidor Web (Porta 8080) e App Oficial God's Eye View (Porta 4173)...
start /min "Rafael-Server" cmd /c "node server/server.js"
start /min "Gods-Eye-View-4173" cmd /c "cd /d apps\gods-eye-view && npm run dev"
timeout /t 2 /nobreak >nul
echo Iniciando Cerebro Neural e Detector de Palmas...
start /min "Rafael-Cerebro" cmd /c "set PYTHONIOENCODING=utf-8&& set PYTHONUTF8=1&& python server/cerebro.py"
timeout /t 2 /nobreak >nul
echo Abrindo HUD no Microsoft Edge em Tela Cheia...
start "" "msedge.exe" --app=http://localhost:8080/display1_core/index.html --start-fullscreen
start "" "msedge.exe" --app=http://localhost:8080/display2_entity/index.html --start-fullscreen
exit
