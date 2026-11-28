# Prompt Microsoft 365 Copilot untuk Pengisian Awal Data

Tujuan: mengisi `templat-pengisian-awal-pln-nr.xlsx` dari dokumen yang sudah ada di SharePoint,
OneDrive, Teams, dan Outlook, lalu mengunggahnya sekali jalan di **Impor Data > Pengisian Awal**.

## Cara pakai

1. Buka Microsoft 365 Copilot Chat dalam mode **Work** (bukan Web), supaya jawabannya bersumber
   dari dokumen internal yang boleh Anda akses.
2. Tempel **Prompt 0** sekali di awal percakapan. Ganti semua teks dalam `[kurung siku]`.
3. Jalankan **Prompt 1** untuk memetakan dokumen yang tersedia, lalu Prompt 2 sampai 10 dan 10b satu
   per satu. Prompt 2 sampai 7 mengisi data dasar; Prompt 8 sampai 10b mengisi data pengayaan
   (target, investor, metrik sosial dan lingkungan, tata kelola korporat).
4. Salin setiap tabel hasil ke sheet yang sesuai di templat. Kolom `sumber_dokumen` ikut disalin:
   isinya tersimpan di aplikasi sebagai jejak bukti per baris dan tampil di samping angkanya.
   Dokumen aslinya dapat dilampirkan di halaman proyek (panel Dokumen Bukti).
5. Jalankan **Prompt 12** di Copilot Excel pada templat yang sudah terisi, perbaiki temuannya.
6. Unggah di aplikasi: **Validasi** dulu, perbaiki galat, baru **Impor**.
   Catatan: unggahan workbook oleh Admin langsung berlaku. Sesudah pengisian awal, perubahan faktor
   emisi dan data produksi lewat form atau impor CSV harus disetujui pengguna kedua (menu Persetujuan).
7. Setelah faktor emisi diverifikasi dan angka diperiksa, Admin **mengunci periode** di menu
   Pengguna dan Audit > Periode Pelaporan. Sejak itu angka tahun tersebut tidak berubah lagi.

## Tiga aturan yang tidak boleh dilanggar

- **Copilot adalah pencari dokumen, bukan sumber angka.** Setiap angka harus bisa ditelusuri ke
  berkas. Baris tanpa `sumber_dokumen` jangan diunggah.
- **Kosong lebih baik daripada salah.** Prompt di bawah melarang Copilot memperkirakan. Bila ia
  tetap mengisi tanpa sumber, hapus nilainya.
- **Manusia yang memutuskan.** Untuk angka finansial, faktor emisi, dan skor risiko, pemilik data
  (Portfolio Manager atau ESG Analyst) memeriksa hasil Copilot terhadap dokumen aslinya sebelum unggah.

Copilot hanya melihat berkas yang boleh Anda buka. Bila hasilnya kosong, penyebab paling sering
adalah izin akses atau dokumen yang masih berupa PDF hasil pindai.

---

## Prompt 0 — Konteks (tempel sekali di awal)

```
Anda membantu saya mengumpulkan data portofolio energi terbarukan PT PLN Nusantara Renewables
(PLN NR) untuk diisikan ke templat Excel. PLN NR berinvestasi melalui Joint Venture Company (JVC);
setiap JVC memiliki satu atau lebih proyek pembangkit (PLTS, PLTS terapung, PLTA, PLTM, PLTB).

Cari hanya di sumber berikut: [nama situs SharePoint / folder / kanal Teams, mis. "Portfolio
Management", "Corporate Planning", "ESG & Sustainability"]. Utamakan dokumen terbaru dan dokumen
final (bukan draf).

Aturan yang berlaku untuk seluruh percakapan ini:
1. Jangan memperkirakan, menghitung sendiri, atau mengisi dari pengetahuan umum. Bila sebuah nilai
   tidak tertulis di dokumen, kosongkan selnya.
2. Setiap baris wajib punya kolom sumber_dokumen berisi nama berkas, tautan, dan halaman atau nama
   sheet tempat angka itu berada.
3. Bila dua dokumen memberi angka berbeda, jangan memilih diam-diam. Pakai dokumen yang paling baru,
   lalu tulis di akhir jawaban daftar "KONFLIK" berisi kedua angka dan sumbernya.
4. Jangan mengubah satuan tanpa menyebutnya. Bila dokumen memakai satuan lain, konversikan dan
   tulis nilai aslinya di daftar "KONVERSI" di akhir jawaban.
5. Keluarkan hasil sebagai satu tabel dengan judul kolom persis seperti yang saya minta (huruf
   kecil, tanpa spasi), siap disalin ke Excel. Jangan menambah atau mengganti nama kolom.
6. Angka tanpa pemisah ribuan, desimal memakai titik. Tanggal berformat YYYY-MM-DD.
7. Di akhir setiap jawaban, tulis daftar "TIDAK DITEMUKAN" berisi data yang Anda cari tetapi tidak ada.

Jawab "Siap" bila aturan ini jelas.
```

## Prompt 1 — Peta dokumen sumber

```
Sebelum mengekstrak angka, petakan dulu dokumennya. Cari dokumen PLN NR yang memuat: daftar JVC dan
struktur kepemilikan saham; profil proyek (lokasi, kapasitas, status, COD); PPA; laporan produksi
atau operasi bulanan; model finansial dan memo investasi; AMDAL/ESIA dan kajian risiko; Laporan
Keberlanjutan dan Laporan Tahunan; RKAP dan RJPP.

Buat tabel dengan kolom: jenis_data | nama_berkas | tautan | tanggal_terakhir_diubah | pemilik |
proyek_atau_jvc_terkait | catatan (final/draf, hasil pindai atau bukan).

Lalu sebutkan jenis data yang dokumennya tidak Anda temukan sama sekali.
```

## Prompt 2 — Sheet `JVC`

```
Dari dokumen korporat dan akta/perjanjian pemegang saham, daftar semua JVC tempat PLN NR menjadi
pemegang saham. Satu baris per JVC, kolom persis:

name | partner | established_year | description | sumber_dokumen

- name: nama badan hukum lengkap ("PT ...") persis seperti di akta.
- partner: pemegang saham selain PLN NR; bila lebih dari satu, pisahkan dengan titik koma.
- established_year: tahun pendirian, empat digit.
- description: satu kalimat tentang lingkup usaha JVC.
```

## Prompt 3 — Sheet `Proyek`

```
Untuk setiap proyek di bawah JVC yang sudah Anda daftar, kumpulkan profilnya. Satu baris per
proyek, kolom persis:

name | jvc_name | province | regency | latitude | longitude | technology | capacity_mw | status |
cod_date | cod_baseline_date | ppa_tariff_usd_cent_kwh | ppa_tariff_idr_kwh | equity_share_pct | grid_system | es_category | sumber_dokumen

- jvc_name: harus sama persis dengan kolom name pada tabel JVC.
- technology: hanya salah satu dari Solar PV, Floating Solar, Hydro, Mini Hydro, Wind, Geothermal,
  Biomass. PLTS darat = Solar PV; PLTS terapung = Floating Solar; PLTA = Hydro; PLTM/PLTMH = Mini
  Hydro; PLTB = Wind; PLTP = Geothermal.
- capacity_mw: kapasitas terpasang dalam MW. Untuk PLTS pakai MWac; bila dokumen hanya menyebut MWp,
  kosongkan dan catat di "TIDAK DITEMUKAN".
- status: hanya Development, Construction, atau Operation. Operation berarti sudah COD.
- cod_date: tanggal COD aktual bila sudah beroperasi, atau rencana COD terbaru bila belum.
- cod_baseline_date: rencana COD awal menurut keputusan investasi (FID) atau RKAP pertama yang
  memuat proyek ini. Jangan disamakan dengan cod_date bila dokumennya tidak menyebutkan.
- ppa_tariff_usd_cent_kwh: tarif PPA dalam sen USD per kWh, hanya bila PPA berdenominasi USD.
- ppa_tariff_idr_kwh: tarif PPA dalam Rupiah per kWh, hanya bila PPA berdenominasi Rupiah. Isi
  salah satu saja sesuai mata uang PPA; jangan mengonversi.
- equity_share_pct: persentase saham PLN NR di JVC pemilik proyek (0-100).
- grid_system: sistem ketenagalistrikan tempat proyek tersambung: Jamali, Sumatera, Kalimantan,
  Sulawesi, atau nama sistem lain yang tertulis di dokumen.
- es_category: kategori lingkungan dan sosial A, B, atau C bila tertulis di ESIA atau dokumen
  pemberi pinjaman; bila tidak tertulis, kosongkan.
- latitude dan longitude: derajat desimal, hanya bila tertulis di dokumen.
```

## Prompt 4 — Sheet `Produksi`

Jalankan per proyek atau per tahun agar tabel tidak terpotong.

```
Dari laporan operasi/produksi bulanan, kumpulkan produksi energi proyek [nama proyek] untuk tahun
[tahun awal] sampai [tahun akhir]. Satu baris per bulan, kolom persis:

project_name | period_year | period_month | gwh | availability_pct | sumber_dokumen

- project_name: sama persis dengan kolom name pada tabel Proyek.
- period_month: 1 sampai 12.
- gwh: energi dalam GWh. Bila dokumen memakai MWh bagi 1.000, bila kWh bagi 1.000.000, dan
  cantumkan nilai aslinya di "KONVERSI".
- Utamakan energi yang disalurkan ke PLN di titik transaksi (kWh ekspor / net export). Bila yang
  tersedia hanya produksi bruto, pakai itu dan tulis "bruto" di sumber_dokumen.
- Bila data bulanan tidak ada tetapi angka tahunan ada, buat satu baris dengan period_month = 0.
  Jangan membagi angka tahunan menjadi dua belas.
- availability_pct: availability aktual bulan itu dalam persen, hanya bila tertulis di laporan
  operasi. Jangan menghitungnya sendiri.
- Jangan mengisi bulan yang laporannya tidak Anda temukan.
- sumber_dokumen WAJIB pada sheet ini: baris produksi tanpa sumber ditolak aplikasi.
```

## Prompt 5 — Sheet `Finansial`

```
Dari model finansial terbaru, memo investasi, atau laporan ke komite investasi, kumpulkan angka
kunci tiap proyek. Satu baris per proyek, kolom persis:

project_name | capex_usd_million | opex_usd_million_per_year | project_irr_pct | equity_irr_pct |
lcoe_usd_cent_kwh | irr_basis | as_of | notes | sumber_dokumen

- capex_usd_million: total biaya proyek basis 100% (bukan porsi PLN NR), dalam juta USD.
- opex_usd_million_per_year: biaya operasi tahunan dalam juta USD.
- project_irr_pct dan equity_irr_pct: dalam persen, mis. 9.8.
- irr_basis: "aktual" hanya bila dokumen menyatakan angka realisasi pasca-COD; selain itu "estimasi".
- as_of: tanggal versi model atau tanggal memo.
- notes: tingkat diskonto untuk LCOE, kurs yang dipakai, dan nama/versi model.
- Bila angka dalam Rupiah, jangan dikonversi; kosongkan dan tulis nilai Rupiah beserta kurs yang
  disebut dokumen di "KONVERSI".
- Jangan menghitung IRR atau LCOE sendiri.
```

## Prompt 6 — Sheet `FaktorEmisi`

Jalankan dalam mode **Web**, lalu unduh dokumen resminya dan cocokkan sendiri. Jangan menandai
`is_verified = ya` sebelum ESG Analyst melihat angka itu di dokumen aslinya.

```
Cari publikasi resmi terbaru Direktorat Jenderal Ketenagalistrikan Kementerian ESDM tentang Faktor
Emisi Gas Rumah Kaca (GRK) Sistem Ketenagalistrikan. Saya hanya menerima angka dari dokumen
gatrik.esdm.go.id atau esdm.go.id, bukan dari jurnal, berita, atau situs pihak ketiga.

Berikan: judul dokumen, tahun terbit, tahun data, tautan langsung ke berkasnya, dan tabel dengan
kolom persis:

grid_system | year | factor_tco2_per_mwh | source | is_verified | sumber_dokumen

- Satu baris per sistem ketenagalistrikan per tahun data.
- factor_tco2_per_mwh dalam tCO2/MWh. Sebutkan jenis faktornya (operating margin, build margin,
  atau combined margin) di kolom source, beserta nomor halaman atau tabel.
- is_verified selalu isi "tidak"; verifikasi dilakukan manusia.
- Bila Anda tidak dapat membuka dokumen resminya, katakan demikian dan jangan memberi angka.
```

## Prompt 7 — Sheet `Risiko`

Copilot mengumpulkan bukti; ESG Analyst yang menetapkan skor.

```
Dari AMDAL/ESIA, studi kelayakan, kajian hidrologi atau geoteknik, dan laporan insiden proyek
[nama proyek], kumpulkan bukti tentang tujuh bahaya fisik berikut: banjir dan hujan ekstrem;
kekeringan dan penurunan debit atau muka air; tanah longsor dan sedimentasi; suhu ekstrem; angin
kencang dan badai; kenaikan muka laut dan gelombang; gempa bumi dan aktivitas vulkanik.

Untuk tiap bahaya berikan: kutipan singkat dari dokumen, nama berkas dan halaman, serta usulan skor
1 (rendah), 2 (sedang), atau 3 (tinggi) beserta alasannya. Bila dokumen tidak membahas suatu bahaya,
tulis "tidak dibahas" dan jangan mengusulkan skor.

Setelah itu buat satu baris dengan kolom persis:

project_name | assessed_on | banjir | kekeringan | longsor | panas | angin | pesisir | gempa |
notes | sumber_dokumen

assessed_on = tanggal hari ini. Kosongkan skor bahaya yang tidak dibahas dokumen.
```

Sel skor yang kosong akan ditolak aplikasi: ESG Analyst harus mengisinya sendiri atas dasar
penilaian profesional.

## Prompt 8 — Sheet `Target`

```
Dari RKAP, RJPP, dan studi energy yield (laporan konsultan independen), kumpulkan target produksi
tiap proyek untuk tahun [tahun awal] sampai [tahun akhir]. Satu baris per proyek per tahun, kolom
persis:

project_name | year | target_gwh_rkap | p50_gwh | p90_gwh | target_availability_pct |
m01 | m02 | m03 | m04 | m05 | m06 | m07 | m08 | m09 | m10 | m11 | m12 | sumber_dokumen

- target_gwh_rkap: target produksi setahun penuh menurut RKAP tahun itu, dalam GWh.
- p50_gwh dan p90_gwh: produksi tahunan P50 dan P90 dari studi energy yield, dalam GWh. Sebutkan
  di sumber_dokumen apakah P90 itu satu tahun atau sepuluh tahun. P90 tidak boleh melebihi P50.
- target_availability_pct: target availability menurut PPA atau kontrak O&M, dalam persen.
- m01 sampai m12: target produksi bulanan (GWh) Januari sampai Desember, HANYA bila RKAP atau studi
  energy yield memuat rincian bulanan. Isi kedua belas bulan atau kosongkan semuanya; jumlahnya
  harus sama dengan target setahun (toleransi 5%).
- Jangan membagi target tahunan menjadi dua belas sendiri. Jangan mengisi P50 dengan angka RKAP.
- Bila RKAP direvisi dalam tahun berjalan, pakai revisi terakhir yang disahkan dan catat angka
  awalnya di "KONFLIK".
```

## Prompt 9 — Sheet `InvestorJVC`

Data ini sensitif. Jalankan hanya oleh pihak yang berwenang melihat laporan keuangan JVC.

```
Dari laporan keuangan JVC yang diaudit, perjanjian pemegang saham, perjanjian kredit, dan
compliance certificate kepada pemberi pinjaman, kumpulkan data per JVC untuk tahun buku
[tahun awal] sampai [tahun akhir]. Satu baris per JVC per tahun, kolom persis:

jvc_name | year | equity_paid_usd_million | equity_unpaid_commitment_usd_million |
dividends_received_usd_million | total_debt_usd_million | dscr_actual | dscr_covenant_min |
covenant_notes | sumber_dokumen

- jvc_name: sama persis dengan kolom name pada tabel JVC.
- equity_paid_usd_million: setoran modal PLN NR saja (bukan seluruh pemegang saham), KUMULATIF
  sampai akhir tahun buku, dalam juta USD.
- equity_unpaid_commitment_usd_million: komitmen modal PLN NR yang belum disetor per akhir tahun.
- dividends_received_usd_million: dividen yang diterima PLN NR DALAM tahun buku itu, bukan
  kumulatif dan bukan dividen yang baru diumumkan.
- total_debt_usd_million: saldo pinjaman berbunga JVC per akhir tahun, basis 100%.
- dscr_actual: DSCR yang dilaporkan di compliance certificate periode terakhir tahun itu. Jangan
  menghitung DSCR sendiri dari laporan keuangan.
- dscr_covenant_min: DSCR minimum menurut perjanjian kredit (bukan lock-up atau distribution test;
  bila keduanya ada, tulis ambang distribusi di covenant_notes).
- covenant_notes: kovenan finansial lain (mis. DER, DSRA) beserta statusnya, singkat.
- Bila angka dalam Rupiah, jangan dikonversi; kosongkan dan tulis nilai Rupiah beserta kurs yang
  dipakai laporan di "KONVERSI".
```

## Prompt 10 — Sheet `MetrikESG`

```
Dari laporan K3 bulanan/tahunan, laporan pelaksanaan RKL-RPL, laporan TJSL/CSR, data SDM, log
mekanisme pengaduan, dan Laporan Keberlanjutan, kumpulkan metrik proyek [nama proyek] untuk tahun
[tahun awal] sampai [tahun akhir]. Satu baris per proyek per tahun, kolom persis:

project_name | year | work_hours | lti_count | fatalities | workforce_total | workforce_local |
workforce_female | grievances_received | grievances_resolved | land_acquired_ha |
households_affected | water_m3 | hazardous_waste_ton | environmental_incidents | csr_idr_million |
tkdn_pct | sumber_dokumen

- work_hours: total jam kerja setahun, karyawan dan kontraktor digabung. Bila hanya salah satunya
  yang tersedia, isi itu dan sebutkan cakupannya di sumber_dokumen.
- lti_count dan fatalities: jumlah kejadian setahun. Isi 0 hanya bila laporan menyatakan nihil;
  bila laporannya tidak ditemukan, kosongkan.
- workforce_total, workforce_local, workforce_female: posisi akhir tahun. "Lokal" mengikuti definisi
  dokumen (mis. kabupaten setempat); tulis definisinya di sumber_dokumen.
- grievances_received dan grievances_resolved: pengaduan masyarakat yang tercatat di log pengaduan.
- land_acquired_ha dan households_affected: realisasi pembebasan lahan dan kepala keluarga
  terdampak pada tahun itu.
- water_m3, hazardous_waste_ton, environmental_incidents: dari laporan RKL-RPL.
- csr_idr_million: realisasi belanja TJSL/CSR dalam juta Rupiah.
- tkdn_pct: capaian TKDN proyek menurut verifikasi terakhir.
- Perbedaan antara "nol" dan "tidak dilaporkan" penting: sel kosong berarti tidak dilaporkan.
```

## Prompt 10b — Sheet `TataKelola`

Tingkat korporat PLN NR, bukan per proyek.

```
Dari Laporan Tahunan, laporan tata kelola (GCG), dan laporan sistem pelaporan pelanggaran (WBS)
PT PLN Nusantara Renewables, kumpulkan data tata kelola untuk tahun [tahun awal] sampai
[tahun akhir]. Satu baris per tahun, kolom persis:

year | directors_total | directors_female | commissioners_total | commissioners_independent |
anticorruption_training_pct | code_of_conduct_signed_pct | whistleblower_reports_received |
whistleblower_reports_resolved | corruption_cases | regulatory_sanctions | sumber_dokumen

- Jumlah direksi dan dewan komisaris: posisi akhir tahun buku.
- commissioners_independent: hanya yang dinyatakan independen di laporan.
- anticorruption_training_pct dan code_of_conduct_signed_pct: persen karyawan, sesuai laporan.
- corruption_cases: kasus korupsi yang terkonfirmasi, bukan dugaan atau laporan masuk.
- regulatory_sanctions: sanksi administratif atau denda dari regulator pada tahun itu.
- Isi 0 hanya bila laporan menyatakan nihil; bila tidak dilaporkan, kosongkan.
```

## Prompt 11 — Bukti checklist Equator Principles

Checklist diisi manual di aplikasi (menu Risiko Iklim dan ESG > Checklist), bukan lewat templat.

```
Untuk proyek [nama proyek], cari dokumen yang membuktikan pemenuhan sepuluh Equator Principles
(EP4): EP1 kategorisasi; EP2 penilaian lingkungan dan sosial; EP3 standar yang berlaku; EP4 ESMS
dan rencana aksi; EP5 pelibatan pemangku kepentingan; EP6 mekanisme pengaduan; EP7 tinjauan
independen; EP8 kovenan; EP9 pemantauan dan pelaporan independen; EP10 pelaporan dan transparansi.

Buat tabel: prinsip | dokumen_bukti | tautan | tanggal_dokumen | status_usulan (lengkap / sebagian /
belum) | alasan. Bila tidak ada dokumen, tulis "belum" dan jangan berasumsi.
```

## Prompt 12 — Pemeriksaan sebelum unggah (Copilot di Excel, pada templat terisi)

```
Periksa workbook ini tanpa mengubah isinya, lalu laporkan temuan per sheet dan nomor baris:
1. jvc_name di sheet Proyek yang tidak ada di kolom name sheet JVC.
2. project_name di sheet Produksi, Finansial, atau Risiko yang tidak ada di kolom name sheet Proyek
   (termasuk beda spasi atau huruf besar-kecil).
3. Baris duplikat: proyek-tahun-bulan yang sama di Produksi; sistem-tahun yang sama di FaktorEmisi.
4. Tahun yang punya baris bulanan sekaligus baris tahunan (period_month 0) untuk proyek yang sama.
5. Produksi yang tidak wajar: hitung gwh x 1000 / (capacity_mw x jumlah jam bulan itu). Tandai bila
   hasilnya di atas 1, atau untuk PLTS di luar 0,10-0,30. Nilai sangat kecil atau sangat besar
   biasanya salah satuan (MWh atau kWh).
6. Proyek berstatus Operation tanpa cod_date; latitude tanpa longitude atau sebaliknya.
7. Sel wajib yang kosong dan baris tanpa sumber_dokumen.
8. FaktorEmisi dengan is_verified "ya" tetapi source kosong.
9. project_name di sheet Target dan MetrikESG, serta jvc_name di sheet InvestorJVC, yang tidak ada
   di sheet Proyek atau JVC; dan baris (nama, tahun) yang muncul dua kali.
10. Sheet Target: p90_gwh lebih besar dari p50_gwh; target_gwh_rkap yang berbeda lebih dari 20% dari
    p50_gwh (kemungkinan salah satuan atau salah tahun).
11. Sheet InvestorJVC: ekuitas disetor yang turun dari tahun ke tahun (seharusnya kumulatif);
    dscr_actual di bawah dscr_covenant_min (tandai, jangan diubah).
12. Sheet MetrikESG: workforce_local atau workforce_female melebihi workforce_total; lti_count terisi
    tetapi work_hours kosong.
```

---

## Yang belum tercakup

- **Pemetaan POJK 51/2017 dan IFRS S2.** Aplikasi baru memetakan metrik ke GRI secara indikatif.
- **Risiko iklim berbasis data dan skenario** (proyeksi bahaya, risiko transisi, dampak finansial).
  Sheet Risiko masih penilaian manual.
