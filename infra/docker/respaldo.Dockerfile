# Imagen del cron de respaldo externo (RF-OPS-007; docs/operacion/respaldos.md): cliente de PostgreSQL 17, la CLI de AWS y el
# script infra/respaldo/respaldo.py. No lleva la clave privada ni ningún secreto: todo llega por variables de entorno.
# docker build -f infra/docker/respaldo.Dockerfile -t abasto-respaldo .
# TODO(definitiva): fijar la imagen base por su digest (@sha256:...). Sin red no se pudo obtener; con red,
# `docker buildx imagetools inspect <imagen>` y `FROM <imagen>@sha256:<digest>` (docs/operacion/despliegue-nube.md).
FROM python:3.14.10-slim-bookworm
RUN apt-get update \
 && apt-get install -y --no-install-recommends ca-certificates curl gnupg \
 && install -d /usr/share/postgresql-common/pgdg \
 && curl -fsSL -o /usr/share/postgresql-common/pgdg/apt.postgresql.org.asc https://www.postgresql.org/media/keys/ACCC4CF8.asc \
 && echo "deb [signed-by=/usr/share/postgresql-common/pgdg/apt.postgresql.org.asc] https://apt.postgresql.org/pub/repos/apt bookworm-pgdg main" > /etc/apt/sources.list.d/pgdg.list \
 && apt-get update \
 && apt-get install -y --no-install-recommends postgresql-client-17 awscli \
 && apt-get purge -y curl gnupg && apt-get autoremove -y && rm -rf /var/lib/apt/lists/*
RUN pip install --no-cache-dir "psycopg[binary]==3.3.6" "cryptography==50.0.2"
RUN groupadd --system abasto && useradd --system --gid abasto --home-dir /app --shell /usr/sbin/nologin abasto
WORKDIR /app
COPY infra/__init__.py infra/__init__.py
COPY infra/respaldo/__init__.py infra/respaldo/respaldo.py infra/respaldo/catalogo.py infra/respaldo/clave_publica.huella infra/respaldo/
USER abasto
ENV PYTHONUNBUFFERED=1
CMD ["python", "-m", "infra.respaldo.respaldo", "respaldar"]
