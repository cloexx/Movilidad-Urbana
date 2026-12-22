' Inicia el supervisor sin ventana (usado por el Programador de tareas)
Set fso = CreateObject("Scripting.FileSystemObject")
raiz = fso.GetParentFolderName(fso.GetParentFolderName(WScript.ScriptFullName))
Set sh = CreateObject("WScript.Shell")
sh.CurrentDirectory = raiz & "\servidor"
sh.Run """" & raiz & "\servidor\.venv\Scripts\pythonw.exe"" -m puno.supervisor", 0, False
