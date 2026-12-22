@echo off
schtasks /Delete /TN "PunoEnMovimiento\Servidor" /F
schtasks /Delete /TN "PunoEnMovimiento\Vigilante" /F
echo Tareas eliminadas.
pause
