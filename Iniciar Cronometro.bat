@echo off
set "PYW=%LOCALAPPDATA%\Programs\Python\Python311\pythonw.exe"
if exist "%PYW%" (
  start "" "%PYW%" "%~dp0iniciar.pyw" --mostrar cronometro
) else (
  start "" pythonw "%~dp0iniciar.pyw" --mostrar cronometro
)
