# Imagen de la web (Next.js 16 + Better Auth) para correrla fuera de Vercel (B10, alternativa a Vercel Pro).
# Se construye desde la raíz:  docker build -f infra/docker/web.Dockerfile -t abasto-web .
# Las variables NEXT_PUBLIC_* se leen al compilar: pásalas con --build-arg. El resto se lee al arrancar.
# TODO(definitiva): fijar la imagen base por su digest (@sha256:...). Sin red no se pudo obtener; con red,
# `docker buildx imagetools inspect <imagen>` y `FROM <imagen>@sha256:<digest>` (docs/operacion/despliegue-nube.md).

FROM node:24.11.1-bookworm-slim AS construir
WORKDIR /app
COPY package.json package-lock.json .npmrc ./
COPY apps/web/package.json apps/web/package.json
COPY pruebas_e2e/package.json pruebas_e2e/package.json
RUN npm ci --workspace apps/web --include-workspace-root=false --ignore-scripts
COPY apps/web apps/web
ARG NEXT_PUBLIC_SENTRY_DSN=""
ENV NEXT_TELEMETRY_DISABLED=1 NEXT_PUBLIC_SENTRY_DSN=$NEXT_PUBLIC_SENTRY_DSN
RUN npm run build --workspace apps/web && npm prune --omit=dev --workspace apps/web

FROM node:24.11.1-bookworm-slim
ENV NODE_ENV=production NEXT_TELEMETRY_DISABLED=1 PORT=3000
WORKDIR /app
COPY --from=construir --chown=root:root /app /app
USER node
EXPOSE 3000
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
  CMD ["node", "-e", "fetch('http://127.0.0.1:'+(process.env.PORT||3000)+'/').then(r=>process.exit(r.status<500?0:1)).catch(()=>process.exit(1))"]
WORKDIR /app/apps/web
CMD ["npx", "next", "start", "-p", "3000"]
