@echo off
set "PYW=%LOCALAPPDATA%\Programs\Python\Python311\pythonw.exe"
if exist "%PYW%" (
  start "" "%PYW%" "%~dp0iniciar.pyw"
) else (
  start "" pythonw "%~dp0iniciar.pyw"
)
