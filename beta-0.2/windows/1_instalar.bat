@echo off
chcp 65001 >nul
call "%~dp0_comun.bat"
echo ==========================================================
echo  PUNO EN MOVIMIENTO - Instalacion del servidor
echo ==========================================================
where py >nul 2>nul && (set "BASEPY=py -3") || (set "BASEPY=python")
%BASEPY% --version || (
  echo [ERROR] No se encontro Python. Instala Python 3.11 o superior desde https://www.python.org/downloads/
  echo         y marca la opcion "Add python.exe to PATH".
  pause & exit /b 1
)
if not exist "%PY%" (
  echo Creando entorno virtual en servidor\.venv ...
  %BASEPY% -m venv "%VENV%" || (echo [ERROR] No se pudo crear el entorno virtual & pause & exit /b 1)
)
"%PY%" -m pip install --upgrade pip
"%PY%" -m pip install -r "%SERVIDOR%\requirements.txt" || (echo [ERROR] Fallo la instalacion de dependencias & pause & exit /b 1)
echo.
set /p GRAFO="Instalar tambien OSMnx para actualizar el grafo vial (opcional, S/N)? "
if /i "%GRAFO%"=="S" "%PY%" -m pip install -r "%SERVIDOR%\requirements-grafo.txt"
echo.
echo Verificando con las pruebas automaticas...
pushd "%SERVIDOR%"
"%PY%" -m pytest -q tests
popd
echo.
echo Instalacion terminada. Siguiente paso: 2_configurar.bat
pause
