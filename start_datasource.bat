@echo off
set "PY=C:\Users\Administrator\AppData\Local\Programs\Python\Python314\python.exe"
set "PYTHONPATH=%~dp0src"
"%PY%" "%~dp0datasource_server.py" --host 0.0.0.0 --port 8000
pause
