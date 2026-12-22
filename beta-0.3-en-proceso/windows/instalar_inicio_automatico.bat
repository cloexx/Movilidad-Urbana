@echo off
chcp 65001 >nul
call "%~dp0_comun.bat"
echo Programando el inicio automatico del servidor al iniciar sesion en Windows...
set "VBS=%~dp0servidor_oculto.vbs"
schtasks /Create /TN "PunoEnMovimiento\Servidor" /TR "wscript.exe \"%VBS%\"" /SC ONLOGON /RL LIMITED /F
rem Vigilante: cada 15 minutos comprueba que el supervisor siga activo (si ya lo esta, no hace nada).
schtasks /Create /TN "PunoEnMovimiento\Vigilante" /TR "wscript.exe \"%VBS%\"" /SC MINUTE /MO 15 /RL LIMITED /F
echo.
echo Listo. El servidor arrancara solo al iniciar sesion y se revisara cada 15 minutos.
echo Recomendado: ejecutar evitar_suspension.bat para que la laptop no se duerma enchufada.
pause
