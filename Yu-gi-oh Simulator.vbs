Option Explicit

Dim shell, files, workspace, executable, project, logs, command, environment, userdata
Set shell = CreateObject("WScript.Shell")
Set files = CreateObject("Scripting.FileSystemObject")
workspace = files.GetParentFolderName(WScript.ScriptFullName)
executable = files.BuildPath(workspace, ".runtime\godot-4.7.2\Godot_v4.7.2-stable_win64.exe")
project = files.BuildPath(workspace, "game")
logs = files.BuildPath(workspace, "logs")

If Not files.FileExists(executable) Or Not files.FileExists(files.BuildPath(project, "project.godot")) Then
    MsgBox "The simulator files are missing. Open Launch Simulator from the YugiohSim folder.", vbExclamation, "Yu-Gi-Oh! Simulator"
    WScript.Quit 1
End If

If Not files.FolderExists(logs) Then files.CreateFolder logs
userdata = files.BuildPath(workspace, ".runtime\appdata")
Set environment = shell.Environment("Process")
environment("APPDATA") = userdata
environment("LOCALAPPDATA") = userdata
shell.CurrentDirectory = workspace
command = Quote(executable) & " --path " & Quote(project) & " --log-file " & Quote(files.BuildPath(logs, "godot.log"))
If WScript.Arguments.Named.Exists("specialcheck") Then
    WScript.Quit shell.Run(command & " -- --smoke --special-check --capture", 1, True)
End If
If WScript.Arguments.Named.Exists("check") Then
    WScript.Quit shell.Run(command & " -- --smoke --capture", 1, True)
End If
shell.Run command, 1, False

Function Quote(value)
    Quote = Chr(34) & value & Chr(34)
End Function
