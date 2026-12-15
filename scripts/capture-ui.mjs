#!/usr/bin/env node
/**
 * Capture desktop + mobile screenshots for UI iteration.
 * Usage: node scripts/capture-ui.mjs [baseUrl]
 */
import { chromium } from "playwright";
import { mkdir } from "fs/promises";
import path from "path";
import { fileURLToPath } from "url";

const base = process.argv[2] ?? "http://localhost:3005";
const root = path.resolve(path.dirname(fileURLToPath(import.meta.url)), "..");
const outDir = path.join(root, "frontend", ".screenshots");

const shots = [
  { name: "desktop-full", width: 1440, height: 900, fullPage: true },
  { name: "desktop-card", width: 1280, height: 800, fullPage: false },
  { name: "mobile-portrait", width: 390, height: 844, fullPage: true },
  { name: "mobile-landscape", width: 844, height: 390, fullPage: false },
];

await mkdir(outDir, { recursive: true });

const browser = await chromium.launch();
for (const shot of shots) {
  const page = await browser.newPage({
    viewport: { width: shot.width, height: shot.height },
    deviceScaleFactor: 2,
  });
  await page.goto(base, { waitUntil: "networkidle", timeout: 120_000 });
  await page.waitForTimeout(800);
  const file = path.join(outDir, `${shot.name}.png`);
  await page.screenshot({ path: file, fullPage: shot.fullPage });
  console.log("wrote", file);
  await page.close();
}
await browser.close();