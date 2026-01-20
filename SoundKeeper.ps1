$scriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Start-Process -WindowStyle Hidden "$scriptDir\.venv\Scripts\pythonw.exe" -ArgumentList "$scriptDir\main.py"