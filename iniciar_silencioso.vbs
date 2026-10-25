Set WshShell = CreateObject("WScript.Shell")
WshShell.CurrentDirectory = CreateObject("Scripting.FileSystemObject").GetParentFolderName(WScript.ScriptFullName)

' Inicia o servidor do Rafael em segundo plano absoluto
WshShell.Run "cmd /c node server/server.js", 0, False

WScript.Sleep 1500

' Abre o Display 1 e Display 2 em tela cheia nativa frameless (sem abas e sem URL)
WshShell.Run "cmd /c start msedge --app=http://localhost:8080/display1_core/index.html --start-fullscreen", 0, False
WshShell.Run "cmd /c start msedge --app=http://localhost:8080/display2_entity/index.html --start-fullscreen", 0, False