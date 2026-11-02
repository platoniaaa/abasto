#!/usr/bin/env bash
# Instala gitleaks en el runner de Linux de CI: baja el tar.gz oficial de `[gitleaks.linux]` de infra/local/binarios.toml
# a una carpeta nueva y vacía, verifica su SHA256 antes de abrirlo y deja el binario en el destino del archivo.
#
# Uso: bash infra/ci/instalar_gitleaks.sh [ruta/a/binarios.toml]
# Variable: PYTHON (intérprete que lee el TOML; por omisión python3, que el runner trae con tomllib).
set -euo pipefail

toml="${1:-$(dirname "$0")/../local/binarios.toml}"
python="${PYTHON:-python3}"

mapfile -t campos < <("$python" - "$toml" <<'PY'
import sys
import tomllib

with open(sys.argv[1], "rb") as archivo:
    datos = tomllib.load(archivo)["gitleaks"]["linux"]
for clave in ("url", "sha256", "destino", "version"):
    # Por el búfer binario, para que un Python de Windows no termine las líneas con CRLF.
    sys.stdout.buffer.write(f"{datos[clave]}\n".encode())
PY
)
url="${campos[0]}"
suma="${campos[1]}"
destino="${campos[2]/#\~/$HOME}"
version="${campos[3]}"

descarga="$(mktemp -d "${TMPDIR:-/tmp}/abasto-gitleaks.XXXXXX")"
trap 'rm -rf "$descarga"' EXIT

curl --fail --silent --show-error --location --proto '=https' --tlsv1.2 --output "$descarga/gitleaks.tar.gz" "$url"

if ! echo "$suma  $descarga/gitleaks.tar.gz" | sha256sum --check --status; then
  echo "El SHA256 de gitleaks no coincide con el de binarios.toml: no se instala." >&2
  exit 1
fi

mkdir "$descarga/contenido"
tar --extract --gzip --file "$descarga/gitleaks.tar.gz" --directory "$descarga/contenido" gitleaks
mkdir -p "$(dirname "$destino")"
install -m 0755 "$descarga/contenido/gitleaks" "$destino"

if [ -n "${GITHUB_PATH:-}" ]; then
  dirname "$destino" >> "$GITHUB_PATH"
fi
echo "gitleaks $version instalado en $destino"
