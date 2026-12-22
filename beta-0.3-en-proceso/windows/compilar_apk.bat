@echo off
chcp 65001 >nul
rem Requiere Android Studio (incluye el SDK y Java). Ejecutar desde esta carpeta.
set "APP=%~dp0..\app-android"
if not exist "%APP%\local.properties" (
  echo sdk.dir=%LOCALAPPDATA:\=\\%\\Android\\Sdk> "%APP%\local.properties"
)
pushd "%APP%"
call gradlew.bat assembleDebug testDebugUnitTest || (echo [ERROR] Fallo la compilacion & popd & pause & exit /b 1)
popd
echo APK generado en app-android\app\build\outputs\apk\debug\app-debug.apk
explorer "%APP%\app\build\outputs\apk\debug"
pause
