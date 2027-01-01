@echo off
gradle %*
if errorlevel 1 exit /b %errorlevel%
