Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)

' Inicia o servidor HTTP/WebSocket (porta 8080) e o Cerebro Neural do Rafael em segundo plano
WshShell.Run "cmd /c node server/server.js", 0, False
WshShell.Run "cmd /c set PYTHONIOENCODING=utf-8&& set PYTHONUTF8=1&& python -u server/cerebro.py > vault\cerebro_live.log 2>&1", 0, False

WScript.Sleep 1800

' Abre o Display 1 (HUD Principal de Particulas + Dossies) e Display 2 (Entidade) em tela cheia nativa frameless
WshShell.Run "cmd /c start msedge --app=http://localhost:8080/display1_core/index.html --start-fullscreen", 0, False
WshShell.Run "cmd /c start msedge --app=http://localhost:8080/display2_entity/index.html --start-fullscreen", 0, False
