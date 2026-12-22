@echo off
rem Variables comunes de los scripts de Puno en movimiento
set "RAIZ=%~dp0.."
set "SERVIDOR=%RAIZ%\servidor"
set "VENV=%SERVIDOR%\.venv"
set "PY=%VENV%\Scripts\python.exe"
set "PYW=%VENV%\Scripts\pythonw.exe"
