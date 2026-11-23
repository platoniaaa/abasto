// Verificación (2) de 08 §3.2: la lista de rutas que registra Better Auth en la versión fijada, insumo de 06 RF-SEG-033.CA2.
//
// Cómo se corre (Git Bash, sin cuentas ni red hacia servicios: solo el registro de npm para instalar el paquete):
//   1. Una carpeta temporal fuera del repositorio, porque ahí no rige el `.npmrc` del repositorio (`before`, `engine-strict`):
//        T=$(mktemp -d -p ~/.cache/abasto-verif) && cd "$T" && echo '{"name":"tmp","private":true}' > package.json
//        npm install --before=<corte de la línea «Segunda fijación» de docs/operacion/versiones.md> --ignore-scripts better-auth@1.7.10
//   2. Se copia este guion a esa carpeta (Node resuelve `better-auth` desde la carpeta del guion) y se corre:
//        cp <repositorio>/infra/verificaciones/rutas_better_auth.mjs . && node rutas_better_auth.mjs > rutas_better_auth_1.7.10.txt
// Solo se versionan el guion y su resultado (`apps/web/pruebas/rutas_better_auth_<versión>.txt`).
//
// Los valores de `clientId` y `clientSecret` son marcas de posición sin sentido: no hay cuentas ni secretos. La base es de memoria.
import { readFileSync } from "node:fs";
import { betterAuth } from "better-auth";
import { memoryAdapter } from "better-auth/adapters/memory";
import { admin, jwt, organization, twoFactor } from "better-auth/plugins";

const version = JSON.parse(readFileSync(new URL("./node_modules/better-auth/package.json", import.meta.url), "utf8")).version;

const auth = betterAuth({
  baseURL: "http://localhost:3000",
  secret: "marca-de-posicion-para-la-verificacion-sin-valor-real",
  database: memoryAdapter({ user: [], session: [], account: [], verification: [], organization: [], member: [], invitation: [], twoFactor: [], jwks: [] }),
  emailAndPassword: { enabled: true },
  socialProviders: { google: { clientId: "marca-de-posicion", clientSecret: "marca-de-posicion" } },
  plugins: [organization(), admin(), twoFactor(), jwt()],
});

// Cada endpoint de `auth.api` lleva su ruta (`path`) y sus métodos (`options.method`). Los que no tienen ruta son solo del servidor.
const filas = [];
for (const [nombre, endpoint] of Object.entries(auth.api)) {
  const metodos = endpoint.options?.method;
  const lista = Array.isArray(metodos) ? metodos : [metodos ?? "GET"];
  filas.push({ nombre, ruta: endpoint.path ?? "(sin ruta: solo servidor)", metodos: lista.join(",") });
}
filas.sort((a, b) => (a.ruta + a.metodos).localeCompare(b.ruta + b.metodos));

console.log(`better-auth ${version} · node ${process.version}`);
console.log("plugins: organization, admin, twoFactor, jwt · correo y contraseña · proveedor social: google");
console.log(`endpoints: ${filas.length}`);
console.log("");
console.log("metodos\truta\tnombre");
for (const f of filas) console.log(`${f.metodos}\t${f.ruta}\t${f.nombre}`);
