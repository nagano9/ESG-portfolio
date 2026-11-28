# PLN NR Green Portfolio

Platform manajemen portofolio ESG dan investasi energi terbarukan untuk PT PLN Nusantara
Renewables: monitoring proyek dan JVC, produksi dan capacity factor, emisi CO₂ dihindari,
ringkasan finansial, risiko iklim, uji tuntas ESG, dan laporan ringkasan ESG.

| Lapisan | Teknologi |
| --- | --- |
| Frontend | Next.js 15 (App Router), TypeScript, Tailwind CSS 4, token dan komponen design system PLN NR |
| Backend | FastAPI, SQLAlchemy 2, PostgreSQL 16 |
| Auth | JWT, empat peran: Admin, Portfolio Manager, ESG Analyst, Viewer |
| Deployment | Docker Compose (db, backend, frontend) |

## Menjalankan dengan Docker Compose

```bash
cp .env.example .env        # lalu GANTI POSTGRES_PASSWORD, SECRET_KEY, SEED_USER_PASSWORD
docker compose up --build
```

- Aplikasi: http://localhost:3000
- API dan dokumentasi OpenAPI: http://localhost:8000/docs

Saat kontainer backend dijalankan, skema dimigrasikan (`alembic upgrade head`) lalu data contoh
dimuat bila basis data masih kosong (`SEED_ON_STARTUP=true`).

### Akun contoh

Kata sandi seluruh akun contoh = nilai `SEED_USER_PASSWORD` yang Anda isi di `.env`. Compose berjalan
dalam mode produksi dan menolak nilai contoh; saat menjalankan lokal tanpa Docker, bawaannya `PlnNR#2026`.

| Email | Peran | Hak |
| --- | --- | --- |
| `admin@plnnr.example` | Admin | Semua, termasuk pengguna dan audit log |
| `pm@plnnr.example` | Portfolio Manager | Proyek, JVC, produksi, finansial, impor data |
| `esg@plnnr.example` | ESG Analyst | Faktor emisi, asumsi scope, risiko, checklist ESG |
| `viewer@plnnr.example` | Viewer | Membaca dan mengunduh laporan |

Ganti kata sandi atau nonaktifkan akun contoh di menu **Pengguna dan Audit** sebelum dipakai sungguhan.

## Menjalankan secara lokal (tanpa Docker)

```bash
# 1. PostgreSQL
createuser plnnr --pwprompt && createdb plnnr -O plnnr

# 2. Backend
cd backend
python -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env
.venv/bin/alembic upgrade head      # membuat/memperbarui skema
.venv/bin/uvicorn app.main:app --reload --port 8000
.venv/bin/python -m pytest          # 30 uji; memakai SQLite in-memory, tidak menyentuh PostgreSQL

# 3. Frontend
cd frontend
npm install
cp .env.example .env.local
npm run dev                          # http://localhost:3000
npx playwright install chromium      # sekali saja
npm run e2e                          # 6 uji browser; butuh aplikasi berjalan dengan data contoh
```

## Environment variables

| Variabel | Dipakai oleh | Bawaan | Keterangan |
| --- | --- | --- | --- |
| `DATABASE_URL` | backend | `postgresql+psycopg://plnnr:plnnr_dev@localhost:5432/plnnr` | Disusun otomatis oleh Compose |
| `SECRET_KEY` | backend | placeholder | Kunci tanda tangan JWT. **Wajib diganti** |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | backend | `480` | Masa berlaku sesi |
| `CORS_ORIGINS` | backend | `http://localhost:3000` | Asal frontend, pisahkan dengan koma |
| `SEED_ON_STARTUP` | backend | `true` | Memuat data contoh bila basis data masih kosong |
| `SEED_DEMO_DATA` | backend | `true` | `false` untuk pemakaian nyata: hanya akun awal dan asumsi scope, tanpa proyek, produksi, dan faktor emisi contoh |
| `SEED_USER_PASSWORD` | backend | `PlnNR#2026` | Kata sandi akun contoh |
| `FALLBACK_EMISSION_FACTOR` | backend | `0` | Dipakai hanya bila tabel faktor emisi kosong |
| `APPROVAL_REQUIRED` | backend | `true` | Maker-checker untuk faktor emisi, asumsi scope, produksi, hapus proyek |
| `AUTO_CREATE_SCHEMA` | backend | `false` | `true` hanya untuk uji/dev cepat tanpa Alembic |
| `LOGIN_MAX_FAILURES` / `LOGIN_LOCKOUT_MINUTES` | backend | `5` / `15` | Pembatasan percobaan login per email dan alamat klien |
| `ENVIRONMENT` | backend | `development` | `production` (diset Compose): menolak `SECRET_KEY` bawaan atau < 32 karakter, dan sandi akun contoh bawaan |
| `INVESTOR_VIEW_ROLES` | backend | `admin,portfolio_manager` | Peran yang boleh melihat data investor |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM`, `APP_URL` | backend | kosong | Email pengajuan dan hasil persetujuan; kosongkan `SMTP_HOST` untuk mematikan |
| `NEXT_PUBLIC_API_URL` | frontend | `http://localhost:8000` | URL API dari sisi browser; ditanam saat build |
| `POSTGRES_USER/PASSWORD/DB` | compose | – | Kredensial kontainer PostgreSQL |

## Struktur proyek

```
backend/app
  models.py            Users, JVCs, Projects, ProductionRecords, EmissionFactors, RiskAssessments,
                       + FinancialSnapshots, ScopeAssumptions, ChecklistItems, AuditLogs
  schemas.py           validasi input (Pydantic)
  security.py          JWT + matriks peran
  audit.py             pencatat audit (pelaku, waktu, nilai sebelum-sesudah)
  services/emissions.py  capacity factor, emisi dihindari, Scope 1/2/3, pemilihan faktor emisi
  services/risk.py       skoring risiko fisik + templat Equator Principles
  services/reports.py    PDF (reportlab) dan Excel (openpyxl)
  services/importer.py   impor CSV/Excel dengan validasi per baris
  routers/             auth, projects (+JVC, finansial), production, emissions, dashboard, risk, reports (+impor)
  services/approvals.py, controlled.py   maker-checker dan tindakan terkendali
  routers/enrichment.py  target vs aktual, investor, metrik S dan G, periode, peringatan
  routers/evidence.py    lampiran, kurs, tata kelola korporat, kelengkapan data
  services/notify.py     email SMTP (opsional)
  seed.py              data contoh
backend/migrations     migrasi Alembic
frontend/src
  design-system/tokens token design system PLN NR (disalin apa adanya)
  components/ds        komponen yang diport dari design system
  components/ui        primitif aplikasi baru (lihat docs/DESIGN_SYSTEM.md)
  app/(app)/...        dashboard, projects, jvcs, production, financials, emissions, risk, reports, import, admin
frontend/e2e           uji browser Playwright
docs/DESIGN_SYSTEM.md  catatan pemakaian design system dan komponen tambahan
```

## Fitur

1. **Proyek dan JVC** – CRUD, filter, pengurutan, ekspor CSV. Satu JVC memiliki banyak proyek.
2. **Produksi** – input bulanan atau tahunan (GWh), capacity factor otomatis, tren per proyek dan portofolio.
3. **Emisi dihindari** – faktor emisi grid per sistem dan tahun (dapat diubah), Scope 1/2/3 sederhana, intensitas, kumulatif, basis 100% dan porsi ekuitas, halaman Metodologi.
4. **Dashboard eksekutif** – KPI kapasitas, produksi, emisi; peta interaktif; komposisi teknologi dan status.
5. **Ringkasan finansial** – CAPEX, OPEX, IRR proyek dan ekuitas (aktual/estimasi), LCOE.
6. **Risiko iklim dan ESG** – skor risiko fisik Low/Medium/High, checklist Equator Principles EP1–EP10.
7. **Laporan ESG** – ringkasan PDF dan Excel.
8. **Impor data** – CSV/Excel untuk proyek dan produksi, validasi dulu baru simpan, all-or-nothing.
   **Pengisian awal** (khusus Admin): satu workbook Excel multi-sheet untuk JVC, proyek, produksi,
   finansial, faktor emisi, risiko, target, data investor per JVC, dan metrik sosial dan tata kelola. Templat: `docs/templat-pengisian-awal-pln-nr.xlsx`
   (juga dapat diunduh dari aplikasi); prompt pengumpulan data: `docs/PROMPT_COPILOT_365.md`.
9. **RBAC dan audit log** – ditegakkan di API (bukan hanya disembunyikan di UI).
10. **Target vs aktual** – RKAP, P50/P90, capaian terhadap target prorata, pergeseran jadwal COD.
    Dashboard membandingkan tahun berjalan dengan periode dan proyek yang sama tahun sebelumnya.
11. **Sudut pandang investor** – per JVC: ekuitas disetor, komitmen, dividen, cash yield, DPI,
    DSCR terhadap kovenan.
12. **Metrik sosial, lingkungan, dan tata kelola** – LTIFR, tenaga kerja lokal, pengaduan, lahan, air,
    limbah B3, CSR, TKDN, dengan rujukan indikatif ke GRI.
13. **Penguncian periode pelaporan** – Admin mengunci satu tahun; angka emisi dibekukan sebagai
    snapshot dan seluruh jalur tulis untuk tahun itu ditolak. Periode tidak bisa dikunci selama
    faktor emisinya belum diverifikasi. Membuka kunci wajib beralasan dan tercatat di audit log.
14. **Maker-checker** – perubahan faktor emisi, asumsi Scope 1/2/3, data produksi (form dan impor
    CSV), sistem grid/porsi ekuitas/kapasitas proyek, impor CSV proyek, dan penghapusan proyek masuk antrean **Persetujuan** dan baru berlaku setelah disetujui
    pengguna lain yang berwenang. Pengaju tidak bisa menyetujui pengajuannya sendiri, termasuk Admin.
    Validasi tetap dijalankan saat diajukan dan diulang saat disetujui.
15. **Peringatan** – dashboard menampilkan hal yang perlu perhatian: proyek tertinggal dari target,
    di bawah P90, COD mundur, DSCR melanggar atau mendekati kovenan, risiko fisik tinggi, fatalitas,
    pengaduan terbuka, faktor emisi belum diverifikasi, periode belum dikunci, pengajuan menunggu.
16. **Riwayat finansial** – setiap perubahan ringkasan finansial proyek menyimpan versi sebelumnya.
17. **Pengamanan akun** – ganti kata sandi sendiri (sesi lain langsung diakhiri); percobaan masuk
    dibatasi per email dan alamat klien; mode produksi menolak kunci JWT bawaan.
18. **Jejak bukti** – setiap baris data menyimpan sumber dokumennya (kolom `sumber_dokumen` pada
    templat ikut tersimpan), dan dokumen bukti dapat dilampirkan pada proyek serta tingkat korporat.
19. **Kelengkapan data** – matriks proyek × bulan: sudah dilaporkan, tanpa sumber, belum masuk,
    belum jatuh tempo; laporan yang terlambat muncul sebagai peringatan.
20. **Availability, pendapatan PPA, dan Rupiah** – availability aktual per bulan; estimasi pendapatan
    = produksi × tarif; tarif boleh Rp/kWh dan dikonversi dengan kurs tahunan (menu Admin > Kurs).
21. **Tata kelola korporat** – komposisi direksi dan komisaris, antikorupsi, WBS, sanksi, per tahun.
22. **Arsip proyek** – status Diarsipkan mengeluarkan proyek dari KPI tanpa menghapus riwayatnya;
    proyek dengan data di periode terkunci tidak dapat dihapus.
23. **Notifikasi email** – penyetuju menerima email saat ada pengajuan; pengaju menerima hasilnya.

## Contoh perhitungan CO₂ dihindari

```
Emisi dihindari (tCO₂e) = Produksi (GWh) × 1.000 (MWh/GWh) × Faktor emisi grid (tCO₂/MWh)
```

PLTS Terapung Cirata, tahun 2025, data contoh:

| Langkah | Perhitungan | Hasil |
| --- | --- | --- |
| Produksi | jumlah 12 catatan bulanan | 244,1 GWh |
| Faktor emisi | sistem Jamali, tahun faktor terbaru ≤ 2025 | 0,870 tCO₂/MWh |
| **Emisi dihindari** | 244,1 × 1.000 × 0,870 | **≈ 212.344 tCO₂e** |
| Scope 1 | 244,1 × 0,30 tCO₂e/GWh | ≈ 73 tCO₂e |
| Scope 2 | 244,1 × 1.000 × 0,5% × 0,870 | ≈ 1.062 tCO₂e |
| Scope 3 | 244,1 × 48 tCO₂e/GWh | ≈ 11.716 tCO₂e |
| Dihindari bersih | 212.344 − (73 + 1.062 + 11.716) | ≈ 199.494 tCO₂e |
| Porsi ekuitas PLN NR | 212.344 × 51% | ≈ 108.296 tCO₂e |
| Capacity factor | 244.100 MWh ÷ (145 MW × 8.760 jam) | 19,2% |

Halaman **Metodologi** di aplikasi menampilkan contoh yang sama dengan angka langsung dari basis
data, sehingga selalu mengikuti faktor emisi dan data produksi terkini. Uji
`test_avoided_emissions_worked_example` mengunci rumusnya.

## Hal yang wajib diketahui sebelum dipakai untuk pelaporan

- **Faktor emisi grid bawaan adalah placeholder, bukan angka resmi.** Publikasi resmi terbaru tidak
  berhasil saya verifikasi saat membangun aplikasi ini, jadi nilai awal (Jamali 0,87; Sumatera 0,79;
  Kalimantan 1,10; Sulawesi 0,60; Nasional 0,85) ditandai **Belum diverifikasi** dan aplikasi
  menampilkan peringatan di dashboard, halaman emisi, dan laporan. ESG Analyst harus memasukkan
  angka dari *Faktor Emisi GRK Sistem Ketenagalistrikan* (Ditjen Ketenagalistrikan, Kementerian ESDM)
  lalu menandainya terverifikasi.
- **Seluruh data contoh ilustratif.** Nama proyek terinspirasi portofolio PLN NR; kapasitas, tarif,
  porsi ekuitas, angka finansial, produksi, dan skor risiko bukan data resmi perusahaan.
- **Scope 1 dan Scope 2 memakai asumsi ilustratif**; Scope 3 memakai median siklus hidup IPCC AR5
  sebagai proksi. Ini penyaringan awal, bukan inventarisasi GRK.
- **Skema dikelola Alembic** (`backend/migrations`). Setelah mengubah `models.py`:
  `alembic revision --autogenerate -m "..."` lalu `alembic upgrade head`. Basis data dari versi
  sebelum Alembic harus dibuat ulang sekali (`docker compose down -v`).
- **Pengajuan hanya memuat kolom yang diubah.** Perubahan lain yang dibuat setelah pengajuan tetap
  bertahan; bila kolom yang diajukan sendiri sudah berubah, pengajuan ditolak sebagai basi.
- **Laporan periode terkunci dibangun dari snapshot**: kapasitas, daftar proyek, risiko, target,
  investor, dan metrik ikut beku. Dashboard tetap menampilkan keadaan terkini.
- **Sumber dokumen wajib untuk setiap catatan produksi**, lewat form, API, maupun impor.
- **Viewer tidak membaca antrean persetujuan maupun data investor** (lihat `INVESTOR_VIEW_ROLES`).
- **Maker-checker tidak mencakup semua data.** Data proyek lain (nama, lokasi, status, COD, tarif),
  target, finansial, data investor, metrik, dan risiko langsung berlaku (tercatat di audit log, dibekukan saat periode dikunci). Pengisian awal
  lewat workbook oleh Admin juga langsung berlaku. Tim satu orang dapat mematikannya dengan
  `APPROVAL_REQUIRED=false`.
- **Target prorata memakai profil musiman** produksi proyek itu sendiri bila tidak ada target
  bulanan; proyek tanpa satu tahun penuh riwayat masih dihitung linier.
- **Pembatasan login disimpan di memori proses**, jadi hanya efektif untuk satu instans backend. Di
  belakang reverse proxy, jalankan uvicorn dengan `--proxy-headers` agar alamat klien terbaca benar.
- **Lampiran disimpan di basis data** (maks. 10 MB per berkas) supaya ikut tercadangkan bersama
  datanya. Untuk volume besar, pindahkan ke object storage.
- **Mata uang.** Hanya tarif PPA yang mendukung Rupiah; CAPEX, OPEX, ekuitas, dan dividen tetap USD.
- **Cadangan data** belum diotomatisasi: jadwalkan `pg_dump` volume `pgdata` di luar aplikasi.
- **Warna status menyimpang dari design system** demi kontras WCAG AA; lihat `docs/DESIGN_SYSTEM.md`.
- **Belum ada:** SSO korporat, risiko iklim berbasis data dan skenario, pemetaan POJK 51/IFRS S2,
  ringkasan peringatan berkala lewat email (email baru dikirim untuk pengajuan dan persetujuan).
- **Token sesi disimpan di `localStorage`.** Untuk produksi, pertimbangkan cookie httpOnly dan SSO
  korporat.
- **PDF memakai Helvetica**, karena berkas huruf merek tidak tersedia untuk ditanam.
- **Peta** memakai ubin CARTO/OpenStreetMap yang dimuat dari internet oleh browser pengguna.

## Catatan design system

Lihat [`docs/DESIGN_SYSTEM.md`](docs/DESIGN_SYSTEM.md): token mana yang dipakai, komponen mana yang
diport, komponen baru apa yang ditambahkan, dan keputusan merek yang masih perlu persetujuan.
