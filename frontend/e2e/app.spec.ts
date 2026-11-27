import { expect, test, type Page } from "@playwright/test";

const PASSWORD = process.env.SEED_USER_PASSWORD ?? "PlnNR#2026";

async function login(page: Page, user: "admin" | "pm" | "esg" | "viewer") {
  await page.goto("/login");
  await page.fill("input[type=email]", `${user}@plnnr.example`);
  await page.fill("input[type=password]", PASSWORD);
  await page.click("button[type=submit]");
  await expect(page.getByRole("heading", { name: "Portofolio Energi Terbarukan PLN NR" })).toBeVisible();
}
const dialog = (page: Page) => page.getByRole("dialog");
const field = (page: Page, label: string) => dialog(page).locator(`label:has-text("${label}") >> .control`).first();

test("dashboard menampilkan KPI, peringatan, dan tidak ada galat halaman", async ({ page }) => {
  const errors: string[] = [];
  page.on("pageerror", (e) => errors.push(e.message));
  await login(page, "viewer");
  await expect(page.getByText("Kapasitas beroperasi")).toBeVisible();
  await expect(page.getByRole("heading", { name: "Perlu Perhatian" })).toBeVisible();
  for (const path of ["/projects", "/production", "/performance", "/emissions", "/emissions/methodology", "/esg-metrics", "/risk", "/reports"]) {
    await page.goto(path);
    await expect(page.locator("h1")).toBeVisible();
    await page.waitForLoadState("networkidle");
    expect(await page.evaluate(() => document.documentElement.scrollWidth - window.innerWidth), `${path} melebar`).toBeLessThanOrEqual(0);
  }
  expect(errors).toEqual([]);
});

test("viewer tidak melihat aksi tulis maupun menu data", async ({ page }) => {
  await login(page, "viewer");
  await page.goto("/projects");
  await expect(page.getByText("PLTS Terapung Cirata").first()).toBeVisible();
  await expect(page.getByRole("button", { name: "Tambah Proyek" })).toHaveCount(0);
  await expect(page.locator("nav").getByText("Impor Data")).toHaveCount(0);
  await expect(page.locator("nav").getByText("Persetujuan")).toHaveCount(0);
  await expect(page.locator("nav").getByText("Investor (JVC)")).toHaveCount(0);
  await page.goto("/investor");
  await expect(page.getByText("tidak memiliki akses ke data investor")).toBeVisible();
  await page.goto("/admin");
  await expect(page.getByText("hanya tersedia untuk peran Admin")).toBeVisible();
});

test("maker-checker: perubahan faktor emisi baru berlaku setelah disetujui pengguna lain", async ({ browser }) => {
  const esg = await (await browser.newContext()).newPage();
  const admin = await (await browser.newContext()).newPage();
  const row = (p: Page) => p.locator('tr:has-text("Sulawesi")');
  const openConfig = async (p: Page) => { await p.goto("/emissions"); await p.getByRole("tab", { name: "Faktor Emisi dan Asumsi" }).click(); await expect(row(p)).toBeVisible(); };
  const submit = async (p: Page, value: string) => {
    await openConfig(p);
    await row(p).getByRole("button", { name: "Ubah" }).click();
    await field(p, "Faktor emisi (tCO₂/MWh)").fill(value);
    await dialog(p).getByRole("button", { name: "Simpan" }).click();
    await expect(p.getByText("menunggu persetujuan")).toBeVisible();
  };
  const approve = async (p: Page) => {
    await p.goto("/approvals");
    await p.locator('tr:has-text("Sulawesi")').getByRole("button", { name: "Setujui" }).click();
    await dialog(p).getByRole("button", { name: "Setujui" }).click();
    await expect(p.getByText("Pengajuan disetujui")).toBeVisible();
  };

  await login(esg, "esg");
  await submit(esg, "0,61");
  await expect(row(esg).locator("td").nth(2)).toHaveText("0,600"); // belum berlaku
  await esg.goto("/approvals");
  await expect(esg.locator('tr:has-text("Sulawesi")').getByRole("button", { name: "Setujui" })).toHaveCount(0); // tidak bisa menyetujui sendiri

  await login(admin, "admin");
  await approve(admin);
  await openConfig(admin);
  await expect(row(admin).locator("td").nth(2)).toHaveText("0,610");

  // kembalikan: diajukan admin, disetujui ESG
  await submit(admin, "0,60");
  await approve(esg);
  await openConfig(esg);
  await expect(row(esg).locator("td").nth(2)).toHaveText("0,600");
});

test("penolakan wajib beralasan dan memakai dialog aplikasi", async ({ browser }) => {
  const pm = await (await browser.newContext()).newPage();
  const admin = await (await browser.newContext()).newPage();
  await login(pm, "pm");
  await pm.goto("/production");
  await pm.getByRole("button", { name: "Input Produksi" }).click();
  await field(pm, "Proyek").selectOption({ label: "PLTS IKN Nusantara (50 MW)" });
  await field(pm, "Tahun").fill("2026");
  await field(pm, "Periode").selectOption("11");
  await field(pm, "Produksi (GWh)").fill("6,1");
  await dialog(pm).getByRole("button", { name: "Simpan" }).click();
  await expect(dialog(pm).getByText("Cantumkan sumber dokumen")).toBeVisible(); // jejak bukti wajib
  await field(pm, "Sumber dokumen").fill("Uji e2e - laporan operasi Nov 2026");
  await dialog(pm).getByRole("button", { name: "Simpan" }).click();
  await expect(pm.getByText("menunggu persetujuan")).toBeVisible();

  await login(admin, "admin");
  await admin.goto("/approvals");
  const item = admin.locator('tr:has-text("PLTS IKN Nusantara · 2026-11")').first();
  await item.getByRole("button", { name: "Tolak" }).click();
  const confirm = dialog(admin).getByRole("button", { name: "Tolak" });
  await expect(confirm).toBeDisabled();
  await dialog(admin).locator("textarea").fill("Data uji, bukan laporan nyata");
  await confirm.click();
  await expect(admin.getByText("Pengajuan ditolak")).toBeVisible();
});

test("lampiran bukti dapat diunggah dan dihapus pada halaman proyek", async ({ page }) => {
  await login(page, "pm");
  await page.goto("/projects");
  await page.getByRole("link", { name: "PLTS Terapung Cirata" }).click();
  await expect(page.getByRole("heading", { name: "Dokumen Bukti" })).toBeVisible();
  const name = `uji-e2e-${Date.now()}.pdf`;
  await page.setInputFiles('input[aria-label="Berkas bukti"]', { name, mimeType: "application/pdf", buffer: Buffer.from("%PDF-1.4 uji") });
  await page.getByLabel("Keterangan berkas").fill("Uji e2e");
  await page.getByRole("button", { name: "Unggah" }).click();
  const row = page.locator(`tr:has-text("${name}")`);
  await expect(row).toBeVisible();
  await row.getByRole("button", { name: "Hapus" }).click();
  await dialog(page).getByRole("button", { name: "Hapus" }).click();
  await expect(row).toHaveCount(0);
});

test("matriks kelengkapan dan estimasi pendapatan tampil di halaman produksi", async ({ page }) => {
  await login(page, "viewer");
  await page.goto("/production");
  await expect(page.getByRole("heading", { name: /Kelengkapan Laporan Bulanan/ })).toBeVisible();
  await expect(page.getByText(/Estimasi pendapatan PPA/)).toBeVisible();
});
