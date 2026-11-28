"""Ringkasan ESG (PDF dan Excel) dengan KPI utama laporan keberlanjutan."""
from __future__ import annotations

import io
from datetime import date
from pathlib import Path

from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from sqlalchemy.orm import Session

from ..routers.dashboard import build_dashboard
from . import emissions as em

# Token warna design system PLN NR (tokens/colors.css)
NAVY, CYAN, TEAL, PAPER, LINE, NAVY75 = "#00507C", "#00ADEF", "#00A2BA", "#F1F6FA", "#DFDFDF", "#407C9D"
LOGO = Path(__file__).resolve().parent.parent / "assets" / "logo-pln-nr-color.png"


def idn(value: float | None, digits: int = 0) -> str:
    """Format angka Indonesia: titik ribuan, koma desimal."""
    if value is None:
        return "–"
    s = f"{value:,.{digits}f}"
    return s.replace(",", "§").replace(".", ",").replace("§", ".")


def freeze(data: dict) -> dict:
    """Isi laporan dalam bentuk yang dapat disimpan di snapshot periode."""
    from .approvals import jsonable

    return jsonable({**data, "rows": [r.dict() for r in data["rows"]], "kpis": [list(k) for k in data["kpis"]]})


def build_data(db: Session, year: int | None) -> dict:
    from ..models import ReportingPeriod

    dash = build_dashboard(db, year)
    sel = dash["selected_year"]
    period = db.query(ReportingPeriod).filter(ReportingPeriod.year == sel).first() if sel else None
    if period is not None and "report" in (period.snapshot or {}):
        # Periode terkunci: laporan dibangun dari snapshot, bukan dari data terkini
        frozen = dict(period.snapshot["report"])
        frozen["rows"] = [em.EmissionRow(**r) for r in frozen["rows"]]
        frozen["kpis"] = [tuple(k) for k in frozen["kpis"]]
        frozen["dash"] = {**frozen["dash"], "years": dash["years"]}  # pilihan tahun tetap mengikuti data terkini
        frozen["locked"] = True
        return frozen
    rows = em.compute_rows(db, sel) if sel else []
    totals = em.summarize(rows)
    k = dash["kpis"]
    kpis = [
        ("Kapasitas terpasang beroperasi", k["operational_mw"], "MW", 1),
        ("Kapasitas dalam konstruksi", k["construction_mw"], "MW", 1),
        ("Kapasitas dalam pengembangan", k["development_mw"], "MW", 1),
        ("Kapasitas porsi ekuitas PLN NR", k["net_equity_mw"], "MW", 1),
        (f"Produksi energi terbarukan {sel}", totals["gwh"], "GWh", 1),
        (f"Emisi dihindari {sel} (basis 100%)", totals["avoided_tco2e"], "tCO2e", 0),
        (f"Emisi dihindari {sel} (porsi ekuitas)", totals["avoided_equity_tco2e"], "tCO2e", 0),
        (f"Emisi dihindari kumulatif s.d. {sel}", k["cumulative_avoided_tco2e"], "tCO2e", 0),
        ("Emisi Scope 1", totals["scope1_tco2e"], "tCO2e", 0),
        ("Emisi Scope 2", totals["scope2_tco2e"], "tCO2e", 0),
        ("Emisi Scope 3 (estimasi siklus hidup)", totals["scope3_tco2e"], "tCO2e", 0),
        ("Intensitas emisi operasional (Scope 1+2)", totals["intensity_tco2e_per_gwh"], "tCO2e/GWh", 2),
        ("Emisi dihindari bersih", totals["net_avoided_tco2e"], "tCO2e", 0),
    ]
    from ..routers.enrichment import build_esg_metrics, build_investor, build_performance
    from .periods import locked_years

    perf, inv, esg = build_performance(db, sel), build_investor(db, sel), build_esg_metrics(db, sel)
    if perf["selected_year"] == sel and perf["summary"]["achievement"] is not None:
        kpis.append((f"Capaian produksi terhadap target prorata {sel}", perf["summary"]["achievement"] * 100, "%", 1))
    if esg["selected_year"] == sel:
        e = esg["summary"]
        kpis += [
            ("LTIFR (per 1 juta jam kerja)", e["ltifr"], "", 2),
            ("Fatalitas", e["fatalities"], "kejadian", 0),
            ("Tenaga kerja lokal", e["local_pct"], "%", 1),
            ("Pekerja perempuan", e["female_pct"], "%", 1),
            ("Pengaduan masyarakat terselesaikan", e["grievance_resolution_pct"], "%", 1),
            ("Insiden lingkungan", e["environmental_incidents"], "kejadian", 0),
        ]
    return {"year": sel, "kpis": kpis, "rows": rows, "dash": dash, "totals": totals, "perf": perf, "inv": inv, "esg": esg,
            "locked": sel in locked_years(db)}


NOTE = (
    "Emisi dihindari = produksi (GWh) x 1.000 x faktor emisi grid (tCO2/MWh) per sistem "
    "ketenagalistrikan. Scope 1, 2 dan 3 adalah estimasi sederhana berbasis asumsi per teknologi."
)
UNVERIFIED = "Sebagian faktor emisi grid belum ditandai terverifikasi; angka emisi bersifat indikatif."


def build_pdf(db: Session, year: int | None) -> bytes:
    d = build_data(db, year)
    buf = io.BytesIO()
    doc = SimpleDocTemplate(
        buf, pagesize=landscape(A4), leftMargin=18 * mm, rightMargin=18 * mm,
        topMargin=14 * mm, bottomMargin=14 * mm, title=f"Ringkasan ESG PLN NR {d['year']}",
    )
    navy = colors.HexColor(NAVY)
    h1 = ParagraphStyle("h1", fontName="Helvetica-Bold", fontSize=20, leading=24, textColor=navy)
    h2 = ParagraphStyle("h2", fontName="Helvetica-Bold", fontSize=12, leading=16, textColor=navy, spaceBefore=10, spaceAfter=6)
    small = ParagraphStyle("small", fontName="Helvetica", fontSize=7.5, leading=10, textColor=colors.HexColor(NAVY75))

    def table(data: list[list], widths: list[float], num_from: int = 1) -> Table:
        t = Table(data, colWidths=widths, repeatRows=1)
        t.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("FONTNAME", (0, 1), (-1, -1), "Helvetica"),
                    ("FONTSIZE", (0, 0), (-1, -1), 8.5),
                    ("TEXTCOLOR", (0, 0), (-1, -1), navy),
                    ("LINEBELOW", (0, 0), (-1, 0), 1.5, navy),
                    ("LINEBELOW", (0, 1), (-1, -1), 0.5, colors.HexColor(LINE)),
                    ("ALIGN", (num_from, 0), (-1, -1), "RIGHT"),
                    ("VALIGN", (0, 0), (-1, 0), "BOTTOM"),
                    ("TOPPADDING", (0, 0), (-1, -1), 5),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
                ]
            )
        )
        return t

    status = "angka terkunci" if d["locked"] else "angka belum dikunci, masih dapat berubah"
    title = Paragraph(f"Ringkasan Kinerja ESG Portofolio<br/>Tahun Pelaporan {d['year'] or '–'}<br/><font size=9 color='{NAVY75}'>Status: {status}</font>", h1)
    head = Table(
        [[title, Image(str(LOGO), width=62 * mm, height=62 * mm * 576 / 2160) if LOGO.exists() else ""]],
        colWidths=[185 * mm, 76 * mm],
    )
    head.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"), ("ALIGN", (1, 0), (1, 0), "RIGHT")]))
    rule = Table([["", ""]], colWidths=[32 * mm, 229 * mm], rowHeights=[1.2 * mm])
    rule.setStyle(TableStyle([("BACKGROUND", (0, 0), (0, 0), colors.HexColor(CYAN)), ("BACKGROUND", (1, 0), (1, 0), colors.HexColor("#BFD3DE"))]))

    story: list = [head, Spacer(1, 4 * mm), rule, Paragraph("Indikator Utama", h2)]
    story.append(table([["Indikator", "Nilai", "Satuan"]] + [[n, idn(v, dg), u] for n, v, u, dg in d["kpis"]], [150 * mm, 55 * mm, 56 * mm]))
    story.append(Paragraph("Kinerja per Proyek", h2))
    prows = [["Proyek", "Teknologi", "Sistem grid", "Produksi\n(GWh)", "Faktor\n(tCO2/MWh)", "Emisi dihindari\n(tCO2e)", "Porsi ekuitas\n(tCO2e)"]]
    for r in d["rows"]:
        prows.append([r.project_name, r.technology, r.grid_system, idn(r.gwh, 1), idn(r.factor, 3), idn(r.avoided_tco2e), idn(r.avoided_equity_tco2e)])
    if len(prows) == 1:
        prows.append(["Data produksi belum tersedia", "", "", "", "", "", ""])
    story.append(table(prows, [70 * mm, 32 * mm, 30 * mm, 30 * mm, 33 * mm, 36 * mm, 30 * mm], num_from=3))
    story.append(Paragraph("Portofolio Proyek", h2))
    plist = [["Proyek", "JVC", "Provinsi", "Status", "Kapasitas\n(MW)", "Ekuitas\nPLN NR (%)", "Risiko\nfisik"]]
    for p in d["dash"]["projects"]:
        plist.append([p["name"], p["jvc_name"][:38], p["province"], p["status"], idn(p["capacity_mw"], 1), idn(p["equity_share_pct"], 1), p["risk_level"] or "–"])
    story.append(table(plist, [62 * mm, 68 * mm, 36 * mm, 26 * mm, 26 * mm, 26 * mm, 17 * mm], num_from=4))
    story.append(Spacer(1, 5 * mm))
    note = NOTE + (" " + UNVERIFIED if d["totals"]["unverified_factors"] else "")
    story.append(Paragraph(f"<b>Catatan:</b> {note}", small))
    story.append(Paragraph(f"<b>Sumber:</b> PLN NR Green Portfolio, dicetak {date.today().strftime('%d-%m-%Y')}. www.ptplnnr.com", small))
    doc.build(story)
    return buf.getvalue()


def build_xlsx(db: Session, year: int | None, include_investor: bool = True) -> bytes:
    d = build_data(db, year)
    wb = Workbook()
    head_font = Font(bold=True, color="FFFFFF")
    head_fill = PatternFill("solid", fgColor=NAVY[1:])
    navy_font = Font(color=NAVY[1:])
    rule = Border(bottom=Side(style="thin", color=LINE[1:]))

    def sheet(ws, title: str, header: list[str], rows: list[list], widths: list[int]) -> None:
        ws.title = title
        ws.append(header)
        for c in ws[1]:
            c.font, c.fill, c.alignment = head_font, head_fill, Alignment(vertical="center")
        for row in rows:
            ws.append(row)
        for r in ws.iter_rows(min_row=2):
            for c in r:
                c.font, c.border = navy_font, rule
                if isinstance(c.value, float):
                    c.number_format = "#,##0.00"
        from openpyxl.utils import get_column_letter

        for i, w in enumerate(widths):
            ws.column_dimensions[get_column_letter(i + 1)].width = w
        ws.freeze_panes = "A2"

    sheet(wb.active, "KPI Utama", ["Indikator", "Nilai", "Satuan", "Tahun pelaporan"],
          [[n, v, u, d["year"]] for n, v, u, _ in d["kpis"]], [46, 18, 14, 16])
    sheet(wb.create_sheet(), "Emisi per Proyek",
          ["Proyek", "Teknologi", "Sistem grid", "Tahun", "Produksi (GWh)", "Faktor emisi (tCO2/MWh)", "Tahun faktor",
           "Faktor terverifikasi", "Emisi dihindari (tCO2e)", "Scope 1", "Scope 2", "Scope 3", "Dihindari bersih", "Ekuitas PLN NR (%)", "Dihindari porsi ekuitas"],
          [[r.project_name, r.technology, r.grid_system, r.year, r.gwh, r.factor, r.factor_year, "Ya" if r.factor_verified else "Belum",
            r.avoided_tco2e, r.scope1_tco2e, r.scope2_tco2e, r.scope3_tco2e, r.net_avoided_tco2e, r.equity_share_pct, r.avoided_equity_tco2e] for r in d["rows"]],
          [34, 16, 14, 8, 16, 22, 12, 18, 22, 12, 12, 12, 16, 18, 22])
    sheet(wb.create_sheet(), "Portofolio",
          ["Proyek", "JVC", "Teknologi", "Status", "Provinsi", "Kabupaten/Kota", "Kapasitas (MW)", "Ekuitas PLN NR (%)", "Risiko fisik"],
          [[p["name"], p["jvc_name"], p["technology"], p["status"], p["province"], p["regency"], p["capacity_mw"], p["equity_share_pct"], p["risk_level"] or ""] for p in d["dash"]["projects"]],
          [34, 44, 16, 14, 20, 22, 16, 18, 14])
    sheet(wb.create_sheet(), "Tren Tahunan", ["Tahun", "Produksi (GWh)", "Emisi dihindari (tCO2e)"],
          [[a["year"], a["gwh"], a["avoided_tco2e"]] for a in d["dash"]["annual"]], [10, 18, 24])
    if d["perf"]["selected_year"] == d["year"]:
        sheet(wb.create_sheet(), "Target vs Aktual",
              ["Proyek", "Bulan tercatat", "Aktual (GWh)", "Dasar target", "Target setahun (GWh)", "Target prorata (GWh)", "Capaian (%)", "P50 (GWh)", "P90 (GWh)", "Di bawah P90"],
              [[r["project_name"], r["months_reported"], r["actual_gwh"], r["target_basis"] or "", r["target_gwh"], r["prorata_target_gwh"],
                round(r["achievement"] * 100, 1) if r["achievement"] is not None else None, r["p50_gwh"], r["p90_gwh"], "Ya" if r["below_p90"] else ""] for r in d["perf"]["rows"]],
              [34, 14, 14, 14, 20, 20, 14, 12, 12, 14])
    if include_investor and d["inv"]["selected_year"] == d["year"]:
        sheet(wb.create_sheet(), "Investor JVC",
              ["JVC", "Ekuitas disetor (USD juta)", "Komitmen belum disetor", "Dividen diterima", "Dividen kumulatif", "Cash yield (%)", "DPI (x)", "Utang JVC", "DSCR aktual", "DSCR kovenan", "Headroom"],
              [[r["jvc_name"], r["equity_paid_usd_million"], r["equity_unpaid_commitment_usd_million"], r["dividends_received_usd_million"], r["cumulative_dividends_usd_million"],
                r["cash_yield_pct"], r["dpi"], r["total_debt_usd_million"], r["dscr_actual"], r["dscr_covenant_min"], r["dscr_headroom"]] for r in d["inv"]["rows"] if r["has_data"]],
              [44, 24, 22, 18, 18, 14, 10, 14, 12, 14, 12])
    if d["esg"]["selected_year"] == d["year"]:
        from ..routers.enrichment import METRIC_FIELDS

        sheet(wb.create_sheet(), "Metrik S dan G", ["Proyek", "LTIFR", *METRIC_FIELDS],
              [[r["project_name"], r["ltifr"], *[r[k] for k in METRIC_FIELDS]] for r in d["esg"]["rows"]], [34, 10] + [18] * len(METRIC_FIELDS))
    ws = wb.create_sheet("Catatan")
    ws.append(["Catatan metodologi"])
    ws.append([NOTE])
    if d["totals"]["unverified_factors"]:
        ws.append([UNVERIFIED])
    ws["A1"].font = Font(bold=True, color=NAVY[1:])
    ws.column_dimensions["A"].width = 140
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
