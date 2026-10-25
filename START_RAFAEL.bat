@echo off
cd /d "%~dp0"
start "" "http://localhost:8080/display1"
python server\cerebro.py
pause
