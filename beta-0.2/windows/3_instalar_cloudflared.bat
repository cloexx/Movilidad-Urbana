@echo off
chcp 65001 >nul
call "%~dp0_comun.bat"
echo Instalando Cloudflare Tunnel (cloudflared)...
where cloudflared >nul 2>nul && (echo cloudflared ya esta instalado & cloudflared --version & pause & exit /b 0)
where winget >nul 2>nul && (
  winget install --id Cloudflare.cloudflared -e --accept-source-agreements --accept-package-agreements && goto fin
)
echo winget no disponible: descargando el ejecutable oficial desde GitHub...
if not exist "%RAIZ%\herramientas" mkdir "%RAIZ%\herramientas"
powershell -NoProfile -Command "Invoke-WebRequest -Uri 'https://github.com/cloudflare/cloudflared/releases/latest/download/cloudflared-windows-amd64.exe' -OutFile '%RAIZ%\herramientas\cloudflared.exe'"
if exist "%RAIZ%\herramientas\cloudflared.exe" (echo Guardado en herramientas\cloudflared.exe) else (echo [ERROR] No se pudo descargar)
:fin
echo.
echo Si winget lo instalo, cierra y vuelve a abrir esta ventana para que se reconozca el comando.
pause
