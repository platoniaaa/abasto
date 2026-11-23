# Levanta todo Abasto en local en 3030/8030: PostgreSQL de este worktree, API, trabajador y web.
# Lo llama infra/local/levantar_abasto_3030.cmd (doble clic) en una ventana propia, así los procesos no dependen de la sesión
# de Claude ni de otra terminal. Es repetible: lo que ya está escuchando no se vuelve a levantar.
# TODO(definitiva): en producción esto lo hacen Render y Vercel; este lanzador es solo para el equipo local.
param([switch]$Construir)
$ErrorActionPreference = "Stop"
$raiz = (Resolve-Path "$PSScriptRoot\..\..").Path
Set-Location $raiz
function Escuchando([int]$puerto) { [bool](Get-NetTCPConnection -State Listen -LocalPort $puerto -ErrorAction SilentlyContinue) }
$puertoBd = [int]((Get-Content .env | Where-Object { $_ -match '^BD_PUERTO=' }) -replace '^BD_PUERTO=', '').Trim('"')
New-Item -ItemType Directory -Force .local\logs | Out-Null

if (Escuchando $puertoBd) { Write-Host "PostgreSQL ya escucha en $puertoBd." }
else {
  $binPg = "$env:LOCALAPPDATA\Programs\abasto\postgresql-17.11\pgsql\bin\postgres.exe"
  if (-not (Test-Path $binPg)) { throw "No está $binPg; corre primero infra.local.levantar (ver README)." }
  # postgres.exe directo y no pg_ctl: así queda como proceso propio, con registro en .local\pg.
  Start-Process -WindowStyle Hidden -FilePath $binPg -ArgumentList '-D', '.local\pg\datos', '-p', "$puertoBd", '-c', 'listen_addresses=127.0.0.1' -RedirectStandardOutput .local\pg\postgres_b.out -RedirectStandardError .local\pg\postgres_b.err
  $plazo = (Get-Date).AddSeconds(30)
  while (-not (Escuchando $puertoBd)) { if ((Get-Date) -gt $plazo) { throw "PostgreSQL no arrancó; mira .local\pg\postgres_b.err" }; Start-Sleep -Milliseconds 500 }
  Write-Host "PostgreSQL arriba en $puertoBd."
}

if ((Escuchando 8030) -or (Escuchando 3030)) {
  Write-Host "Ya hay algo en 8030 o 3030: no levanto API, trabajador ni web otra vez. Para reiniciar, cierra esos procesos."
} else {
  $construir = $Construir -or -not (Test-Path apps\web\.next\BUILD_ID)
  if ($construir) { & "$PSScriptRoot\levantar_3030.ps1" -Construir } else { & "$PSScriptRoot\levantar_3030.ps1" }
  $plazo = (Get-Date).AddSeconds(60)
  while (-not ((Escuchando 8030) -and (Escuchando 3030))) { if ((Get-Date) -gt $plazo) { throw "La API o la web no levantaron; mira .local\logs" }; Start-Sleep -Seconds 1 }
}
Write-Host ""
Write-Host "Abasto listo: http://localhost:3030 (API en http://localhost:8030). Registros en .local\logs."
Write-Host "Puedes cerrar esta ventana: los procesos siguen corriendo."
