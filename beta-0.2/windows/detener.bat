@echo off
chcp 65001 >nul
call "%~dp0_comun.bat"
pushd "%SERVIDOR%"
"%PY%" -m puno.supervisor detener
popd
pause
