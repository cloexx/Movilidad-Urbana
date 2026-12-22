@echo off
chcp 65001 >nul
call "%~dp0_comun.bat"
pushd "%SERVIDOR%"
echo Creando copia de seguridad verificada...
"%PY%" -m puno.respaldos crear
echo.
"%PY%" -m puno.respaldos listar
popd
echo Las copias estan en servidor\datos\respaldos. Copialas tambien a un disco externo o a la nube.
pause
