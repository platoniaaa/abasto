# Imagen de la API y del trabajador de Abasto (B10). La misma imagen sirve para los tres procesos; cambia solo el comando:
#   abasto-api          la API (FastAPI + uvicorn) en $PORT
#   abasto-trabajador   el trabajador de Procrastinate aparte (TRABAJADOR_EN_PROCESO=no en la API)
#   python apps/api/migraciones/desplegar.py   las migraciones, paso previo al despliegue (nunca al arrancar la API)
# Se construye desde la raíz del repositorio:
#   docker build -f infra/docker/api.Dockerfile --target api -t abasto-api .
#   docker build -f infra/docker/api.Dockerfile --target trabajador -t abasto-trabajador .
# TODO(definitiva): fijar las imágenes base por su digest (@sha256:...). Sin red en el equipo de desarrollo no se pudo obtener;
# con red: `docker buildx imagetools inspect python:3.14.10-slim-bookworm` (y lo mismo para ghcr.io/astral-sh/uv:0.13.6) y
# escribir `FROM python:3.14.10-slim-bookworm@sha256:<digest>` (docs/operacion/despliegue-nube.md, «Imágenes por digest»).

FROM ghcr.io/astral-sh/uv:0.13.6 AS uv

FROM python:3.14.10-slim-bookworm AS construir
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_COMPILE_BYTECODE=1 UV_LINK_MODE=copy UV_PYTHON_DOWNLOADS=never UV_PYTHON=/usr/local/bin/python3.14
WORKDIR /app
# Primero solo lo que define las dependencias: la capa se reusa mientras uv.lock no cambie.
COPY pyproject.toml uv.lock .python-version ./
COPY apps/api/pyproject.toml apps/api/pyproject.toml
COPY packages/engine/pyproject.toml packages/engine/pyproject.toml
RUN uv sync --frozen --no-dev --package abasto-api --no-install-workspace
COPY packages/engine packages/engine
COPY apps/api/src apps/api/src
COPY apps/api/migraciones apps/api/migraciones
COPY apps/api/alembic.ini apps/api/alembic.ini
RUN uv sync --frozen --no-dev --package abasto-api --no-editable

FROM python:3.14.10-slim-bookworm AS ejecucion
# Sin root: el proceso no puede escribir fuera de /tmp.
RUN groupadd --system abasto && useradd --system --gid abasto --home-dir /app --shell /usr/sbin/nologin abasto
WORKDIR /app
COPY --from=construir --chown=root:root /app /app
ENV PATH="/app/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PORT=8000
USER abasto

# El trabajador aparte: sin puerto; su salud la mira la API en /api/v1/salud/trabajador.
FROM ejecucion AS trabajador
CMD ["abasto-trabajador"]

# La API (objetivo por defecto, el último).
FROM ejecucion AS api
EXPOSE 8000
# Chequeo de salud: solo el proceso, sin tocar la base (igual que healthCheckPath de Render).
HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD ["python", "-c", "import os,urllib.request,sys; sys.exit(0 if urllib.request.urlopen(f'http://127.0.0.1:{os.environ.get(\"PORT\",\"8000\")}/api/v1/salud', timeout=4).status == 200 else 1)"]
CMD ["abasto-api"]
