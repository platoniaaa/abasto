# Deja la API en 8080 y la web en 3080 (rama proto/google, con Google y Microsoft simulados) corriendo desacopladas, con BETTER_AUTH_URL coherente. No toca .env.
# La clave de Abastin, si está, se hereda del entorno: $env:ANTHROPIC_API_KEY = "..." antes de correr este archivo.
# Uso, desde la raíz: powershell -File infra/local/levantar_3080.ps1 [-Construir]
param([switch]$Construir)
$raiz = (Resolve-Path "$PSScriptRoot\..\..").Path
Set-Location $raiz
$cambios = @{
  PORT = "8080"; BETTER_AUTH_URL = "http://localhost:3080"; API_URL = "http://localhost:8080"; ABASTO_WEB_URL = "http://localhost:3080"
  ABASTO_WEB_ORIGEN = "http://localhost:3080"; ABASTO_WEB_JWKS_URL = "http://localhost:3080/api/auth/jwks"; ABASTO_VERSION = "local"; ABASTO_OAUTH_SIMULADO = "1"
}
foreach ($linea in Get-Content .env) {
  if ($linea -match '^([A-Z0-9_]+)=(.*)$' -and $Matches[1] -ne 'ANTHROPIC_API_KEY') {
    [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2].Trim('"'), 'Process')
  }
}
foreach ($par in $cambios.GetEnumerator()) { [Environment]::SetEnvironmentVariable($par.Key, $par.Value, 'Process') }
New-Item -ItemType Directory -Force .local\logs | Out-Null
$node = (Get-Command node).Source
if ($Construir) {
  Push-Location apps\web
  cmd /c "`"$node`" ..\..\node_modules\next\dist\bin\next build > ..\..\.local\logs\build.log 2>&1"
  $resultado = $LASTEXITCODE
  Pop-Location
  if ($resultado -ne 0) { Get-Content .local\logs\build.log -Tail 30; exit 1 }
}
Start-Process -WindowStyle Hidden -FilePath "$raiz\.venv\Scripts\python.exe" -ArgumentList '-c', '"from abasto_api.principal import iniciar_api; iniciar_api()"' -RedirectStandardOutput .local\logs\api.log -RedirectStandardError .local\logs\api.err
Start-Process -WindowStyle Hidden -WorkingDirectory "$raiz\apps\web" -FilePath $node -ArgumentList "$raiz\node_modules\next\dist\bin\next", 'start', '-p', '3080' -RedirectStandardOutput .local\logs\web.log -RedirectStandardError .local\logs\web.err
