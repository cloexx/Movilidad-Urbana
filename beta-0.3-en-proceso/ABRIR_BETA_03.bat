@echo off
setlocal
cd /d "%~dp0"
set "PY=%~dp0servidor\.venv\Scripts\python.exe"
if not exist "%PY%" set "PY=C:\Users\DELL\Downloads\PunoEnMovimiento\PunoEnMovimiento\servidor\.venv\Scripts\python.exe"
if not exist "%PY%" (
    echo No se encuentra el entorno virtual de Python.
    pause
    exit /b 1
)
powershell -NoProfile -Command "try { $r=Invoke-RestMethod 'http://127.0.0.1:8003/api/v1/salud' -TimeoutSec 2; if ($r.version -eq '0.3.0-beta-en-proceso') { exit 0 } else { exit 2 } } catch { exit 1 }"
if errorlevel 2 (
    echo Hay otro servidor usando el puerto 8003. No se modificara.
    pause
    exit /b 1
)
if errorlevel 1 (
    start "Servidor Puno - Beta 0.3" "%PY%" "%~dp0servidor\iniciar_beta03.py"
)
echo Esperando al servidor local...
powershell -NoProfile -Command "for ($i=0;$i -lt 25;$i++) { try { $r=Invoke-RestMethod 'http://127.0.0.1:8003/api/v1/salud' -TimeoutSec 1; if ($r.version -eq '0.3.0-beta-en-proceso') { exit 0 } } catch {}; Start-Sleep -Seconds 1 }; exit 1"
if errorlevel 1 (
    echo El servidor no ha iniciado. Revisa la ventana de Python.
    pause
    exit /b 1
)
start "" "http://127.0.0.1:8003/panel/"
echo El panel esta listo. No cierres la ventana del servidor.
endlocal
