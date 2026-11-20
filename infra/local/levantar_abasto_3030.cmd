@echo off
rem Doble clic: levanta PostgreSQL, API (8030), trabajador y web (3030) en una ventana propia.
rem Agrega -Construir al final de la linea de powershell para recompilar la web.
title Abasto local 3030
powershell -NoProfile -ExecutionPolicy Bypass -File "%~dp0levantar_abasto_3030.ps1" %*
echo.
pause
