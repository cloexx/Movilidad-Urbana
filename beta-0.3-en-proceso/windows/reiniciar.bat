@echo off
chcp 65001 >nul
call "%~dp0_comun.bat"
pushd "%SERVIDOR%"
"%PY%" -m puno.supervisor detener
timeout /t 3 /nobreak >nul
start "" /B "%PYW%" -m puno.supervisor
popd
timeout /t 10 /nobreak >nul
pushd "%SERVIDOR%"
"%PY%" -m puno.supervisor estado
popd
pause
