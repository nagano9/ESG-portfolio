import { defineConfig } from "@playwright/test";

/** Uji ujung-ke-ujung. Membutuhkan aplikasi yang sedang berjalan dengan data contoh
 *  (docker compose up, atau backend + frontend lokal). BASE_URL bawaan http://localhost:3000. */
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  workers: 1, // uji mengubah data bersama (antrean persetujuan), jadi dijalankan berurutan
  retries: 0,
  reporter: [["list"]],
  use: { baseURL: process.env.BASE_URL ?? "http://localhost:3000", viewport: { width: 1440, height: 900 }, trace: "off" },
});
