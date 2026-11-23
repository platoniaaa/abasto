# Igual que infra/local/py.sh, para PowerShell: Python con los paquetes del .venv, y si el python.exe del .venv está
# bloqueado por el Control inteligente de aplicaciones, el intérprete base de uv con PYTHONPATH. No toca seguridad.
# Uso: powershell -ExecutionPolicy Bypass -File infra/local/py.ps1 -m pytest apps/api/tests/cuentas
# Para lanzar procesos aparte: . infra/local/py.ps1 -SoloPreparar deja $AbastoPython y el entorno listos.
# TODO(definitiva): solo existe por el equipo del fundador; en CI el .venv corre normal.
# Sin param(): un script avanzado toma -p, -o, -e... de pytest como parámetros comunes de PowerShell (-PipelineVariable).
$SoloPreparar = $args -contains "-SoloPreparar"
$Resto = @($args | Where-Object { $_ -ne "-SoloPreparar" })
$raizPy = (Resolve-Path "$PSScriptRoot\..\..").Path
$venvPy = "$raizPy\.venv\Scripts\python.exe"
$AbastoPython = $venvPy
$bloqueado = $true
if ($env:ABASTO_PY_BASE -ne "1") { try { & $venvPy -c "" 2>$null; $bloqueado = ($LASTEXITCODE -ne 0) } catch { $bloqueado = $true } }
if ($bloqueado) {
  $home_ = ((Get-Content "$raizPy\.venv\pyvenv.cfg" | Where-Object { $_ -match '^home\s*=' }) -replace '^home\s*=\s*', '').Trim()
  $AbastoPython = Join-Path $home_ "python.exe"
  if (-not (Test-Path $AbastoPython)) { Write-Error "No se encontró el intérprete base de uv en $home_; corre 'uv sync --frozen'."; exit 1 }
  $sitio = "$raizPy\.venv\Lib\site-packages"
  $rutas = @($sitio)
  foreach ($pth in Get-ChildItem "$sitio\*.pth") {
    foreach ($l in Get-Content $pth) { $l = $l.Trim(); if ($l -and -not $l.StartsWith('#') -and -not $l.StartsWith('import')) { $rutas += $l } }
  }
  if ($env:PYTHONPATH) { $rutas += $env:PYTHONPATH }
  $env:PYTHONPATH = $rutas -join ';'
  $env:VIRTUAL_ENV = "$raizPy\.venv"
  $env:PYTHONUTF8 = "1"
}
if (-not $SoloPreparar) { & $AbastoPython @Resto; exit $LASTEXITCODE }
