@echo off
chcp 65001 >nul
call "%~dp0_comun.bat"
if not exist "%PYW%" (echo Ejecuta primero 1_instalar.bat & pause & exit /b 1)
pushd "%SERVIDOR%"
"%PY%" -m puno.supervisor estado | find "en ejecuci" >nul && (echo El servidor ya esta en ejecucion. & popd & goto mostrar)
start "" /B "%PYW%" -m puno.supervisor
popd
echo Iniciando servidor y tunel... espera unos segundos.
timeout /t 12 /nobreak >nul
:mostrar
pushd "%SERVIDOR%"
"%PY%" -m puno.supervisor estado
popd
echo.
echo Panel: http://127.0.0.1:8001/panel/
start "" "http://127.0.0.1:8001/panel/"
pause
