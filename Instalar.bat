@echo off
set "PY=%LOCALAPPDATA%\Programs\Python\Python311\python.exe"
if not exist "%PY%" set "PY=python"
echo Instalando o PySide6 (cerca de 85 MB). Isso so precisa ser feito uma vez.
"%PY%" -m pip install "PySide6-Essentials>=6.8"
echo.
pause
