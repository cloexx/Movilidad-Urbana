@echo off
chcp 65001 >nul
call "%~dp0_comun.bat"
if not exist "%PY%" (echo Ejecuta primero 1_instalar.bat & pause & exit /b 1)
pushd "%SERVIDOR%"
"%PY%" -m puno.admin_cli configurar
popd
echo.
echo Siguiente paso: 3_instalar_cloudflared.bat (acceso desde Internet) y luego iniciar.bat
pause
