@echo off
chcp 65001 >nul
echo Esto evita que la laptop se suspenda mientras este conectada a la corriente.
set /p OK="Continuar (S/N)? "
if /i not "%OK%"=="S" exit /b 0
powercfg /change standby-timeout-ac 0
powercfg /change hibernate-timeout-ac 0
echo Hecho. La pantalla puede apagarse; el servidor sigue funcionando.
pause
