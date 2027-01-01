@echo off
cd /d "%~dp0\..\android"
call gradlew.bat assembleDebug
if errorlevel 1 exit /b %errorlevel%
echo Created android\app\build\outputs\apk\debug\app-debug.apk
