# Deja la API en 8090, el trabajador y la web en 3090 (rama de la nube, B10, con la segunda clave obligatoria) corriendo desacopladas, con BETTER_AUTH_URL coherente. No toca .env.
# La clave de Abastín, si está, se hereda del entorno: $env:ANTHROPIC_API_KEY = "..." (o ABASTO_IA_PROVEEDOR = "gemini" y GEMINI_API_KEY) antes de correr este archivo.
# Uso, desde la raíz: powershell -File infra/local/levantar_3090.ps1 [-Construir] [-SegundaClave si|no]
# `-SegundaClave no` apaga la 2FA obligatoria (para los recorridos que entran por /entrar-local sin segunda clave). El webhook de
# WhatsApp queda con un secreto sintético de local (`WHATSAPP_SECRETO_APP`) para firmar los mensajes simulados del recorrido.
param([switch]$Construir, [ValidateSet("si", "no")][string]$SegundaClave = "si")
$raiz = (Resolve-Path "$PSScriptRoot\..\..").Path
Set-Location $raiz
$cambios = @{
  PORT = "8090"; BETTER_AUTH_URL = "http://localhost:3090"; API_URL = "http://localhost:8090"; ABASTO_WEB_URL = "http://localhost:3090"
  ABASTO_WEB_ORIGEN = "http://localhost:3090"; ABASTO_WEB_JWKS_URL = "http://localhost:3090/api/auth/jwks"; ABASTO_VERSION = "local"
  ABASTO_2FA_OBLIGATORIA = $SegundaClave
  WHATSAPP_SECRETO_APP = $(if ($env:WHATSAPP_SECRETO_APP) { $env:WHATSAPP_SECRETO_APP } else { "secreto-local-de-prueba-whatsapp" })
  # Sin clave, Abastín responde con el cliente simulado de ambiente local: el recorrido no llama a la API real.
  ABASTO_ABASTIN_SIMULADO = $(if ($env:ANTHROPIC_API_KEY -or $env:GEMINI_API_KEY) { "0" } else { "1" })
}
foreach ($linea in Get-Content .env) {
  if ($linea -match '^([A-Z0-9_]+)=(.*)$' -and $Matches[1] -notin 'ANTHROPIC_API_KEY', 'GEMINI_API_KEY', 'ABASTO_IA_PROVEEDOR', 'ABASTO_IA_MODELO') {
    [Environment]::SetEnvironmentVariable($Matches[1], $Matches[2].Trim('"'), 'Process')
  }
}
foreach ($par in $cambios.GetEnumerator()) { [Environment]::SetEnvironmentVariable($par.Key, $par.Value, 'Process') }
New-Item -ItemType Directory -Force .local\logs | Out-Null
$node = (Get-Command node).Source
# Python con los paquetes del .venv; si el python.exe del .venv está bloqueado, el intérprete base de uv (infra/local/py.ps1).
. "$PSScriptRoot\py.ps1" -SoloPreparar
if ($Construir) {
  Push-Location apps\web
  cmd /c "`"$node`" ..\..\node_modules\next\dist\bin\next build > ..\..\.local\logs\build.log 2>&1"
  $resultado = $LASTEXITCODE
  Pop-Location
  if ($resultado -ne 0) { Get-Content .local\logs\build.log -Tail 30; exit 1 }
}
Start-Process -WindowStyle Hidden -FilePath $AbastoPython -ArgumentList '-c', '"from abasto_api.principal import iniciar_api; iniciar_api()"' -RedirectStandardOutput .local\logs\api.log -RedirectStandardError .local\logs\api.err
# El trabajador manda los correos (invitaciones) al buzón local; con TRABAJADOR_EN_PROCESO=no corre aparte.
Start-Process -WindowStyle Hidden -FilePath $AbastoPython -ArgumentList '-c', '"from abasto_api.principal import iniciar_trabajador; iniciar_trabajador()"' -RedirectStandardOutput .local\logs\trabajador.log -RedirectStandardError .local\logs\trabajador.err
Start-Process -WindowStyle Hidden -WorkingDirectory "$raiz\apps\web" -FilePath $node -ArgumentList "$raiz\node_modules\next\dist\bin\next", 'start', '-p', '3090' -RedirectStandardOutput .local\logs\web.log -RedirectStandardError .local\logs\web.err
