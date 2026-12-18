' Optional launcher: starts the PowerShell background script without showing a window.
Option Explicit
Dim shell, fso, folder, script
Set shell = CreateObject("WScript.Shell")
Set fso = CreateObject("Scripting.FileSystemObject")
folder = fso.GetParentFolderName(WScript.ScriptFullName)
script = "powershell.exe -NoProfile -ExecutionPolicy Bypass -File """ & folder & "\start_background.ps1"""
shell.Run script, 0, False
