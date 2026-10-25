@echo off
chcp 65001 >nul
title [2/2] RAFAEL CEREBRO 1.0.0 - LOGS AO VIVO
color 0A
cd /d "C:\Users\LUCAS\Documents\Projetos\Projeto Jarvis\rafael-system"
echo ================================================================================
echo   [CEREBRO 1.0.0] Iniciando Consciencia, 280 Agentes e WebSocket Nativo...
echo ================================================================================
"C:\Users\LUCAS\AppData\Local\Python\pythoncore-3.14-64\python.exe" -u server\cerebro.py
echo.
echo [!] O Cerebro parou com o erro acima! Pressione qualquer tecla...
pause

