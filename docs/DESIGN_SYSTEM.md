# Catatan Design System

Aplikasi ini dibangun di atas design system **PLN Nusantara Renewables** yang sudah ada. Design
system tersebut berorientasi slide (diturunkan dari template presentasi korporat), sehingga ia
menyediakan token, aset merek, dan komponen exhibit, tetapi **tidak** menyediakan primitif aplikasi
seperti tombol, input, atau modal. Dokumen ini mencatat apa yang dipakai apa adanya, apa yang
diport, dan apa yang ditambahkan.

## 1. Dipakai apa adanya

| Sumber di design system | Lokasi di aplikasi |
| --- | --- |
| `tokens/colors.css`, `typography.css`, `spacing.css`, `effects.css`, `consulting.css`, `base.css` | `frontend/src/design-system/tokens/` (salinan tanpa perubahan) |
| `tokens/fonts.css` | Nilai sama; `@import` Google Fonts dipindah menjadi `<link>` di `app/layout.tsx` karena `@import` jarak jauh tidak dapat berada di dalam stylesheet hasil bundel |
| `assets/logo-pln-nr-color.png`, `-white.png` | `frontend/public/assets/` (diperkecil ukurannya, tidak digambar ulang) |
| `assets/deco-lineart-energy.png` | Halaman masuk |

Tailwind dikunci ke token ini: `globals.css` menghapus palet bawaan Tailwind (`--color-*: initial`)
dan hanya mendaftarkan warna design system, sehingga kelas seperti `bg-red-500` tidak tersedia.

## 2. Komponen yang diport (`src/components/ds`)

Nilai visual identik dengan sumbernya; yang berubah hanya tata letak agar responsif.

| Komponen aplikasi | Sumber design system | Dipakai untuk |
| --- | --- | --- |
| `BrandLogo` | `slide-chrome/BrandLogo` | Sidebar, halaman masuk |
| `ActionTitle` | `consulting/ActionTitle` | Judul setiap halaman, dengan lead-in gradien energi |
| `MetricTiles` | `consulting/MetricTiles` | Kartu KPI |
| `DirectBarChart` | `consulting/DirectBarChart` | Status, LCOE, Scope 1/2/3, kinerja proyek |
| `CapacityMixChart` | `energy-finance/CapacityMixChart` | Komposisi teknologi |
| `CarbonImpactStat` | `energy-finance/CarbonImpactStat` | Angka utama emisi dihindari |
| `ReturnsSummaryCard` | `energy-finance/ReturnsSummaryCard` | IRR, LCOE, CAPEX, OPEX |
| `ColumnChart` | `energy-finance/EnergyYieldProfile` | Produksi bulanan dan tahunan, kumulatif emisi |
| `Callout` | `consulting/CalloutSoWhat` | Hasil contoh perhitungan |
| `SourceFooter` | `consulting/SourceFooter` | Sumber dan catatan di bawah setiap tampilan berangka |
| `EmptyDataState` | `consulting/EmptyDataState` | Data belum tersedia |
| `ProgressBar` | `consulting/ProgressBar` | Kelengkapan checklist |
| `StatusPill` | skala status `governance/StatusScorecard` | Status proyek, risiko, verifikasi |

Penyesuaian saat porting: `ColumnChart` mencetak nilai di atas kolom dan menandai bulan tanpa data
dengan garis putus-putus; `CarbonImpactStat` tidak menampilkan kesetaraan (misalnya "setara N
kendaraan") karena design system melarang faktor kesetaraan tanpa sumber.

## 3. Komponen baru (`src/components/ui`)

Belum ada di design system. Dibuat hanya dari token yang ada, mengikuti aturan visualnya.

| Komponen | Aturan design system yang diikuti |
| --- | --- |
| `Button` (primary, secondary, quiet) | Sudut siku; hover meredup (`--hover-dim`), tidak bergerak atau berubah warna |
| `Field` + kelas `.control` (input, select, textarea) | Garis `--border-strong`, fokus `--focus-ring` cyan, tanpa radius |
| `Panel` | Definisi "kartu": persegi putih, garis 1px `--line`, tanpa bayangan |
| `DataTable` | Perluasan `consulting/DataTable`: header tebal di atas garis navy 2px, tanpa zebra, angka tabular rata kanan; ditambah pengurutan |
| `Modal` | `--overlay-navy` dan `--shadow-panel` (token khusus UI layar) |
| `Tabs` | Garis bawah cyan 3px sebagai satu-satunya sinyal |
| `Notice` | Paper + garis kiri; galat memakai navy tebal dan glyph ▼ |
| `AppShell` | Sidebar `--gradient-navy` dengan sinyal kuning; pita `--gradient-energy` di kaki halaman; URL `www.ptplnnr.com` |
| `ProjectMap` | Penanda heksagon (`--hex-clip`) berwarna skala status, dengan glyph |
| `Dialog` (`useDialog`) | Konfirmasi dan isian alasan di atas `Modal`; menggantikan dialog bawaan browser |
| `Attachments` | Panel unggah dan daftar dokumen bukti; area unggah bergaris putus-putus seperti `EmptyDataState` |
| Matriks kelengkapan (halaman Produksi) | Sel persegi dengan glyph ▲ ● ▼; `--signal-tint` untuk terisi, `--status-act` untuk belum masuk |
| `RecordModal` | Form generik satu-baris-per-tahun, memakai `Field` dan `.control` |

## 4. Aturan merek yang diterapkan

- **Tanpa merah.** `#E20613` hanya ada di petir logo. Risiko tinggi, galat validasi, dan status
  "belum" memakai navy dan glyph ▼. Skala status selalu tiga langkah dengan glyph (▲ ● ▼) agar
  makna tidak bergantung pada warna.
- **Satu sinyal.** Cyan di atas putih, kuning di atas navy. Di setiap baris KPI hanya satu kartu
  yang disorot.
- **Tanpa hitam.** Teks isi berwarna navy.
- **Tanpa ikon dan emoji.** Design system tidak memiliki set ikon; navigasi memakai teks, penomoran
  langkah memakai heksagon.
- **Gradien energi hanya sebagai pita atau garis**, tidak pernah di belakang teks.
- **Bahasa dan angka.** Bahasa Indonesia institusional; desimal koma dan ribuan titik (`id-ID`).
- **Setiap tampilan berangka mencantumkan satuan dan sumber atau catatan.**

## 5. Keputusan yang perlu persetujuan pemilik merek

0. **Penyimpangan yang sudah diterapkan: warna pil status.** Design system memakai teks putih di
   atas `--status-ok` (teal) dan `--status-watch` (biru muda). Rasio kontrasnya sekitar 3,1:1 dan
   2,6:1, di bawah ambang WCAG AA 4,5:1 untuk teks 13px. Aplikasi mengubah pil "ok" dan "watch"
   menjadi teks navy di atas `--paper` dengan garis kiri 4px berwarna status (sekitar 8:1); pil
   "act" tetap navy penuh berteks putih. Glyph ▲ ● ▼ tidak berubah. Glyph penanda peta untuk
   status konstruksi juga menjadi navy. Mohon konfirmasi, atau tetapkan warna status baru yang
   lolos kontras supaya bentuk aslinya bisa dikembalikan.

1. **Warna peringatan.** Design system mengizinkan aksen merah terbatas bila konteksnya menuntut
   dan pengguna menyetujuinya. Aplikasi tetap tanpa merah; bila Risk dan Compliance menghendaki
   merah untuk risiko tinggi, cukup ubah `--status-act` di satu tempat.
2. **Judul halaman.** Halaman aplikasi memakai judul berupa label (misalnya "Proyek"), bukan kalimat
   kesimpulan seperti aturan *action title* untuk slide, karena halaman aplikasi adalah alat kerja,
   bukan argumen.
3. **Huruf.** PT Sans adalah pengganti yang ditetapkan design system untuk Myriad Pro. Bila lisensi
   Myriad Pro tersedia, penggantiannya cukup di `tokens/fonts.css`. Laporan PDF masih memakai
   Helvetica.
4. **Primitif aplikasi** di bagian 3 sebaiknya diangkat ke design system bila disetujui, supaya
   aplikasi PLN NR berikutnya tidak membuat ulang.
