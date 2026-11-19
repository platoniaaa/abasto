@echo off
rem Doble clic: levanta PostgreSQL, API (8070), trabajador y web (3070) en una ventana propia.
rem Agrega -Construir al final de la linea de powershell para recompilar la web.
title Abasto local 3070
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0levantar_abasto_3070.ps1" %*
echo.
pause
