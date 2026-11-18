@echo off
rem Doble clic: levanta PostgreSQL, API (8010), trabajador y web (3010) en una ventana propia.
rem Agrega -Construir al final de la linea de powershell para recompilar la web.
title Abasto local
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0levantar_abasto.ps1" %*
echo.
pause
