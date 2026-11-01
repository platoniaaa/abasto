import { expect, test } from "vitest";

import paqueteWeb from "../package.json";
import vercelJson from "../vercel.json";

test("RF-ARQ-011.CA6 · sin vistas previas por rama", () => {
  expect(vercelJson.git.deploymentEnabled).toBe(false);
});

test("RNF-ARQ-001.CA1 · navegadores", () => {
  expect(paqueteWeb.browserslist).toEqual([
    "last 2 Chrome major versions",
    "last 2 Edge major versions",
    "last 2 Firefox major versions",
    "last 2 Safari major versions",
  ]);
});
