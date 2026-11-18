#!/bin/sh
# Corre Python con los paquetes del .venv. Si el python.exe del .venv no puede ejecutarse (en este equipo el Control
# inteligente de aplicaciones de Windows lo bloquea), usa el intérprete base de uv que nombra .venv/pyvenv.cfg y le pasa
# los paquetes por PYTHONPATH, junto con las rutas de los .pth editables. Así sys.executable también los ve en los
# subprocesos (pytest, ruff vía -m). No toca ninguna configuración de seguridad.
# Uso, desde cualquier carpeta: sh infra/local/py.sh -m pytest apps/api/tests/cuentas
# TODO(definitiva): en CI y en Linux el .venv corre normal; este desvío solo existe por el equipo del fundador.
raiz=$(cd "$(dirname "$0")/../.." && { pwd -W 2>/dev/null || pwd; })
if [ -x "$raiz/.venv/bin/python" ]; then exec "$raiz/.venv/bin/python" "$@"; fi
venvpy="$raiz/.venv/Scripts/python.exe"
if [ "${ABASTO_PY_BASE:-}" != "1" ] && "$venvpy" -c "" >/dev/null 2>&1; then exec "$venvpy" "$@"; fi
home=$(sed -n 's/^home *= *//p' "$raiz/.venv/pyvenv.cfg" | tr -d '\r')
base="$home/python.exe"
[ -f "$base" ] || { echo "No se encontró el intérprete base de uv en $home; corre 'uv sync --frozen'." >&2; exit 1; }
sitio="$raiz/.venv/Lib/site-packages"
rutas="$sitio"
for pth in "$sitio"/*.pth; do
  [ -f "$pth" ] || continue
  while IFS= read -r linea || [ -n "$linea" ]; do
    linea=$(printf '%s' "$linea" | tr -d '\r')
    case "$linea" in ''|'#'*|import*) ;; *) rutas="$rutas;$linea" ;; esac
  done < "$pth"
done
PYTHONPATH="$rutas${PYTHONPATH:+;$PYTHONPATH}" VIRTUAL_ENV="$raiz/.venv" PYTHONUTF8=1 exec "$base" "$@"
