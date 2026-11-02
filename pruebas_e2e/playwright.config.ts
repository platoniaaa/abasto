import { defineConfig, devices } from "@playwright/test";

// Recorrido mínimo en tres navegadores (06 RNF-ARQ-001.CA1; el Edge real se revisa aparte, decisión D12).
// WEB_URL, API_URL, ABASTO_VERSION y ABASTO_ESQUEMA_ESPERADO se leen del entorno; los procesos que levanta `webServer`
// heredan el entorno de la corrida, que manda sobre `.env`.
const webUrl = process.env.WEB_URL ?? "http://127.0.0.1:3000";
const apiUrl = process.env.API_URL ?? "http://127.0.0.1:8000";

export default defineConfig({
  testDir: "./pruebas",
  outputDir: "test-results",
  reporter: [["list"]],
  use: {
    baseURL: webUrl,
    trace: "retain-on-failure",
    screenshot: "only-on-failure",
  },
  projects: [
    { name: "chromium", use: { ...devices["Desktop Chrome"] } },
    { name: "firefox", use: { ...devices["Desktop Firefox"] } },
    { name: "webkit", use: { ...devices["Desktop Safari"] } },
  ],
  webServer: [
    {
      command: "npm run start -w apps/web -- -p 3000",
      cwd: "..",
      url: webUrl,
      reuseExistingServer: false,
    },
    {
      command: "uv run --env-file .env abasto-api",
      cwd: "..",
      env: { PORT: "8000" },
      url: `${apiUrl}/api/v1/salud`,
      reuseExistingServer: false,
    },
  ],
});
