@echo off
chcp 65001 >nul
title [1/2] RAFAEL SERVIDOR HTTP + WEBSOCKET (PORTA 8080) - LOGS AO VIVO
color 0B
cd /d "C:\Users\LUCAS\Documents\Projetos\Projeto Jarvis\rafael-system"
echo ================================================================================
echo   [SERVIDOR 8080] Monitorando requisicoes HTTP e WebSocket em tempo real...
echo ================================================================================
node server\server.js
echo.
echo [!] O Servidor Node.js parou com a mensagem acima. Pressione qualquer tecla...
pause
