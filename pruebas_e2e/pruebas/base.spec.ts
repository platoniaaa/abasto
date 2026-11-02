import { expect, test } from "@playwright/test";

for (const ancho of [1280, 360]) {
  test(`RNF-ARQ-001.CA2 · sin desplazamiento horizontal a ${ancho} px`, async ({ page }) => {
    await page.setViewportSize({ width: ancho, height: 800 });
    await page.goto("/");
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= document.documentElement.clientWidth)).toBe(true);
  });
}

test("RF-ARQ-011.CA5 · pie con la versión y franja del ambiente", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByRole("contentinfo")).toContainText(`Versión ${process.env.ABASTO_VERSION!.slice(0, 7)}`);
  await expect(page.getByText("Ambiente de CI")).toBeVisible();
});

test("RF-ARQ-012.CA5 · salud muestra versión y revisión del esquema", async ({ request }) => {
  const r = await request.get(`${process.env.API_URL}/api/v1/salud`);
  expect(await r.json()).toEqual({ estado: "ok", version: process.env.ABASTO_VERSION, esquema: process.env.ABASTO_ESQUEMA_ESPERADO });
});
