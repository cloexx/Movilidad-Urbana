@echo off
chcp 65001 >nul
call "%~dp0_comun.bat"
echo Prueba de envio como si fuera un celular (usa la URL PUBLICA, no 127.0.0.1)
set /p URL="URL publica (https://...): "
set /p CLAVE="Clave del proyecto (PUNO_API_KEY del archivo .env): "
pushd "%SERVIDOR%"
"%PY%" herramientas\cliente_prueba.py --url %URL% --clave %CLAVE%
popd
pause
