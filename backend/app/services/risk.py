"""Skoring risiko fisik iklim sederhana dan templat checklist Equator Principles."""

# Bahaya fisik yang dinilai. Skor tiap bahaya: 1 = rendah, 2 = sedang, 3 = tinggi.
HAZARDS: dict[str, str] = {
    "banjir": "Banjir dan curah hujan ekstrem",
    "kekeringan": "Kekeringan dan penurunan debit atau muka air",
    "longsor": "Tanah longsor dan sedimentasi",
    "panas": "Suhu ekstrem",
    "angin": "Angin kencang dan badai",
    "pesisir": "Kenaikan muka laut dan gelombang",
    "gempa": "Gempa bumi dan aktivitas vulkanik",
}

LOW_MAX = 1.67
MEDIUM_MAX = 2.34


def score_hazards(hazards: dict[str, int]) -> tuple[float, str]:
    """Skor = rata-rata skor bahaya (1-3).

    Low  : rata-rata < 1,67
    Medium: 1,67 <= rata-rata < 2,34
    High : rata-rata >= 2,34
    Eskalasi: satu bahaya berskor 3 menaikkan level minimal ke Medium, dan dua
    bahaya atau lebih berskor 3 menaikkan level ke High.
    """
    values = list(hazards.values())
    score = round(sum(values) / len(values), 2)
    level = "Low" if score < LOW_MAX else "Medium" if score < MEDIUM_MAX else "High"
    threes = sum(1 for v in values if v == 3)
    if threes >= 2:
        level = "High"
    elif threes == 1 and level == "Low":
        level = "Medium"
    return score, level


# Equator Principles EP4 (Juli 2020) — sepuluh prinsip.
EQUATOR_PRINCIPLES: list[tuple[str, str, str]] = [
    ("EP1", "Tinjauan dan Kategorisasi", "Proyek dikategorikan A, B atau C sesuai besaran risiko lingkungan dan sosial."),
    ("EP2", "Penilaian Lingkungan dan Sosial", "ESIA/AMDAL tersedia, termasuk penilaian risiko perubahan iklim dan hak asasi manusia."),
    ("EP3", "Standar Lingkungan dan Sosial yang Berlaku", "Kepatuhan terhadap regulasi nasional, IFC Performance Standards dan EHS Guidelines."),
    ("EP4", "Sistem Manajemen L&S dan Rencana Aksi", "ESMS dan ESMP tersedia; Equator Principles Action Plan disepakati bila ada kesenjangan."),
    ("EP5", "Pelibatan Pemangku Kepentingan", "Konsultasi bermakna dengan masyarakat terdampak; FPIC bila melibatkan masyarakat adat."),
    ("EP6", "Mekanisme Pengaduan", "Mekanisme pengaduan tersedia, mudah diakses, dan terdokumentasi."),
    ("EP7", "Tinjauan Independen", "Konsultan lingkungan dan sosial independen meninjau dokumen penilaian."),
    ("EP8", "Kovenan", "Kovenan kepatuhan lingkungan dan sosial tercantum dalam dokumen pembiayaan."),
    ("EP9", "Pemantauan dan Pelaporan Independen", "Pemantauan independen selama masa pinjaman."),
    ("EP10", "Pelaporan dan Transparansi", "Ringkasan ESIA dipublikasikan; emisi GRK dilaporkan bila melampaui ambang batas."),
]
EP_CODES = {c for c, _, _ in EQUATOR_PRINCIPLES}
