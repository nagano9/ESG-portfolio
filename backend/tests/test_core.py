"""Uji fungsi perhitungan inti dan alur API utama (SQLite in-memory)."""
import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SEED_ON_STARTUP"] = "true"
os.environ["AUTO_CREATE_SCHEMA"] = "true"
os.environ["APPROVAL_REQUIRED"] = "false"  # uji lama menguji jalur langsung; maker-checker diuji terpisah

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.services.emissions import (  # noqa: E402
    avoided_emissions,
    capacity_factor,
    period_hours,
    scope_emissions,
)
from app.services.risk import score_hazards  # noqa: E402

PASSWORD = "PlnNR#2026"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


def auth(client: TestClient, email: str) -> dict:
    r = client.post("/api/auth/login", data={"username": email, "password": PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_period_hours():
    assert period_hours(2025) == 8760
    assert period_hours(2024) == 8784
    assert period_hours(2024, 2) == 29 * 24


def test_capacity_factor():
    # 145 MW x 8.760 jam = 1.270.200 MWh; 245 GWh -> 19,29%
    assert capacity_factor(245, 145, 2025) == pytest.approx(0.1929, abs=1e-4)
    assert capacity_factor(1, 0, 2025) is None


def test_avoided_emissions_worked_example():
    # 245 GWh x 1.000 x 0,87 tCO2/MWh = 213.150 tCO2e
    assert avoided_emissions(245, 0.87) == pytest.approx(213_150)


def test_scope_emissions():
    s1, s2, s3 = scope_emissions(245, 0.87, 0.3, 0.5, 48)
    assert s1 == pytest.approx(73.5)
    assert s2 == pytest.approx(245 * 1000 * 0.005 * 0.87)
    assert s3 == pytest.approx(11_760)


def test_risk_scoring():
    assert score_hazards({"banjir": 1, "panas": 1})[1] == "Low"
    assert score_hazards({"banjir": 2, "panas": 2})[1] == "Medium"
    assert score_hazards({"banjir": 3, "panas": 1, "angin": 1, "gempa": 1})[1] == "Medium"  # eskalasi
    assert score_hazards({"banjir": 3, "longsor": 3, "panas": 1})[1] == "High"


def test_login_rejects_wrong_password(client):
    r = client.post("/api/auth/login", data={"username": "admin@plnnr.example", "password": "salah"})
    assert r.status_code == 401
    assert client.get("/api/projects").status_code == 401


def test_dashboard_consistent_with_emissions(client):
    h = auth(client, "viewer@plnnr.example")
    dash = client.get("/api/dashboard", headers=h).json()
    em = client.get("/api/emissions/summary", headers=h).json()
    assert dash["kpis"]["project_count"] == 8
    assert dash["kpis"]["avoided_tco2e"] == em["totals"]["avoided_tco2e"]
    for row in em["by_project"]:
        assert row["avoided_tco2e"] == pytest.approx(row["gwh"] * 1000 * row["factor"], rel=1e-4)


def test_rbac(client):
    viewer, pm, esg = (auth(client, f"{u}@plnnr.example") for u in ("viewer", "pm", "esg"))
    jvc_id = client.get("/api/jvcs", headers=viewer).json()[0]["id"]
    body = {"name": "PLTS Uji", "jvc_id": jvc_id, "province": "Bali", "technology": "Solar PV",
            "capacity_mw": 10, "status": "Development"}
    assert client.post("/api/projects", json=body, headers=viewer).status_code == 403
    assert client.post("/api/projects", json=body, headers=esg).status_code == 403
    r = client.post("/api/projects", json=body, headers=pm)
    assert r.status_code == 201
    pid = r.json()["id"]
    factor = {"grid_system": "Jamali", "year": 2024, "factor_tco2_per_mwh": 0.8}
    assert client.post("/api/emission-factors", json=factor, headers=pm).status_code == 403
    assert client.get("/api/users", headers=pm).status_code == 403
    assert client.delete(f"/api/projects/{pid}", headers=pm).status_code == 204


def test_validation(client):
    pm = auth(client, "pm@plnnr.example")
    p = next(x for x in client.get("/api/projects", headers=pm).json() if x["name"] == "PLTS Terapung Cirata")
    # 145 MW tidak mungkin menghasilkan 500 GWh dalam satu bulan
    r = client.post("/api/production", json={"project_id": p["id"], "period_year": 2026, "period_month": 11, "gwh": 500}, headers=pm)
    assert r.status_code == 422 and "capacity factor" in r.json()["detail"]
    bad = {**p, "status": "Operation", "cod_date": None}
    assert client.put(f"/api/projects/{p['id']}", json=bad, headers=pm).status_code == 422
    bad = {**p, "latitude": 48.8}  # di luar Indonesia
    assert client.put(f"/api/projects/{p['id']}", json=bad, headers=pm).status_code == 422


def test_factor_change_flows_into_emissions_and_audit(client):
    esg, admin = auth(client, "esg@plnnr.example"), auth(client, "admin@plnnr.example")
    before = client.get("/api/emissions/summary?year=2025", headers=esg).json()
    cirata = next(r for r in before["by_project"] if r["project_name"] == "PLTS Terapung Cirata")
    r = client.post("/api/emission-factors", headers=esg,
                    json={"grid_system": "Jamali", "year": 2025, "factor_tco2_per_mwh": 0.80, "is_verified": True})
    assert r.status_code == 201
    after = client.get("/api/emissions/summary?year=2025", headers=esg).json()
    cirata2 = next(r for r in after["by_project"] if r["project_name"] == "PLTS Terapung Cirata")
    assert cirata2["factor"] == 0.80 and cirata2["factor_verified"] is True
    assert cirata2["avoided_tco2e"] == pytest.approx(cirata["avoided_tco2e"] * 0.80 / 0.87, rel=1e-4)
    logs = client.get("/api/audit-logs?entity=emission_factor", headers=admin).json()
    assert logs and logs[0]["user_email"] == "esg@plnnr.example"
    client.delete(f"/api/emission-factors/{r.json()['id']}", headers=esg)


def test_import_production_dry_run_and_errors(client):
    pm = auth(client, "pm@plnnr.example")
    csv = "project_name;period_year;period_month;gwh;sumber_dokumen\nPLTS Terapung Cirata;2026;11;20,5;Laporan Nov.pdf\nTidak Ada;2026;11;1;x\n"
    r = client.post("/api/imports/production?dry_run=false", headers=pm, files={"file": ("p.csv", csv, "text/csv")})
    body = r.json()
    assert r.status_code == 200 and body["committed"] is False and body["errors"][0]["row"] == 3
    assert not client.get("/api/production?year=2026", headers=pm).json()[0]["period_month"] == 11
    nosrc = "project_name,period_year,period_month,gwh\nPLTS Terapung Cirata,2026,11,20.5\n"
    r = client.post("/api/imports/production?dry_run=false", headers=pm, files={"file": ("p.csv", nosrc, "text/csv")}).json()
    assert r["committed"] is False and "Sumber dokumen wajib" in r["errors"][0]["message"]
    ok = "project_name,period_year,period_month,gwh,sumber_dokumen\nPLTS Terapung Cirata,2026,11,20.5,Laporan Nov 2026.pdf\n"
    r = client.post("/api/imports/production?dry_run=false", headers=pm, files={"file": ("p.csv", ok, "text/csv")})
    assert r.json()["committed"] is True and r.json()["created"] == 1


def test_reports(client):
    h = auth(client, "viewer@plnnr.example")
    pdf = client.get("/api/reports/esg.pdf?year=2025", headers=h)
    assert pdf.status_code == 200 and pdf.content[:4] == b"%PDF"
    xlsx = client.get("/api/reports/esg.xlsx?year=2025", headers=h)
    assert xlsx.status_code == 200 and xlsx.content[:2] == b"PK"


def _fill_template(client, h, rows: dict[str, list[list]]) -> bytes:
    import io

    from openpyxl import load_workbook

    r = client.get("/api/imports/template/workbook", headers=h)
    assert r.status_code == 200
    wb = load_workbook(io.BytesIO(r.content))
    assert wb.sheetnames == ["Petunjuk", "JVC", "Proyek", "Produksi", "Finansial", "FaktorEmisi", "Risiko", "Target", "InvestorJVC", "MetrikESG", "TataKelola"]
    for sheet, data in rows.items():
        for row in data:
            wb[sheet].append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def test_workbook_initial_load(client):
    admin, pm = auth(client, "admin@plnnr.example"), auth(client, "pm@plnnr.example")
    good = {
        "JVC": [["PT Uji Workbook", "Mitra Uji", 2025, ""]],
        "Proyek": [["PLTS Workbook", "PT Uji Workbook", "Bali", "", -8.4, 115.2, "Solar PV", 20, "Operation", "2025-01-01", "2024-10-01", 6.1, "", 51, "Jamali", "B", "Profil proyek.pdf hlm 2"]],
        "Produksi": [["PLTS Workbook", 2025, 3, "2,9", 98.5, "Laporan Mar 2025.pdf"], ["PLTS Workbook", 2025, 4, 3.0, "", "Laporan Apr 2025.pdf"]],
        "TataKelola": [[2023, 4, 1, 4, 2, 90, 100, 1, 1, 0, 0, "Laporan tahunan 2023"]],
        "Finansial": [["PLTS Workbook", 21.5, 0.4, 9.5, 12.0, 6.0, "estimasi", "2026-06-30", ""]],
        "FaktorEmisi": [["Jamali", 2023, 0.8, "Dokumen uji, halaman 1", "ya"]],
        "Risiko": [["PLTS Workbook", "2026-07-01", 1, 2, 1, 2, 1, 3, 1, ""]],
        "Target": [["PLTS Workbook", 2025, 30, 31, 28, 98]],
        "InvestorJVC": [["PT Uji Workbook", 2025, 5.0, 1.0, 0.25, 14, 1.1, 1.2, ""]],
        "MetrikESG": [["PLTS Workbook", 2025, 100000, 1, 0, 20, 15, 4, 2, 1]],
    }
    files = lambda b: {"file": ("isi.xlsx", b, "application/octet-stream")}  # noqa: E731
    content = _fill_template(client, admin, good)
    assert client.post("/api/imports/workbook?dry_run=false", headers=pm, files=files(content)).status_code == 403

    # validasi saja: tidak ada yang tersimpan
    r = client.post("/api/imports/workbook?dry_run=true", headers=admin, files=files(content)).json()
    assert r["errors"] == [] and r["committed"] is False and r["created"] == 11
    assert not any(p["name"] == "PLTS Workbook" for p in client.get("/api/projects", headers=admin).json())

    # satu baris salah di sheet terakhir membatalkan seluruh berkas
    bad = {**good, "Risiko": [["PLTS Workbook", "2026-07-01", 1, 2, 1, 2, 1, 5, 1, ""]]}
    r = client.post("/api/imports/workbook?dry_run=false", headers=admin, files=files(_fill_template(client, admin, bad))).json()
    assert r["committed"] is False and r["errors"][0]["sheet"] == "Risiko" and r["errors"][0]["row"] == 2
    assert not any(j["name"] == "PT Uji Workbook" for j in client.get("/api/jvcs", headers=admin).json())

    r = client.post("/api/imports/workbook?dry_run=false", headers=admin, files=files(content)).json()
    assert r["committed"] is True, r
    p = next(p for p in client.get("/api/projects", headers=admin).json() if p["name"] == "PLTS Workbook")
    assert p["jvc_name"] == "PT Uji Workbook" and p["es_category"] == "B" and p["source_ref"] == "Profil proyek.pdf hlm 2"
    mar = next(x for x in client.get(f"/api/production?project_id={p['id']}&year=2025", headers=admin).json() if x["period_month"] == 3)
    assert mar["source_ref"] == "Laporan Mar 2025.pdf" and mar["availability_pct"] == 98.5  # jejak bukti ikut tersimpan
    assert client.get("/api/governance?year=2023", headers=admin).json()["derived"]["commissioners_independent_pct"] == 50.0
    assert client.get(f"/api/projects/{p['id']}/financial", headers=admin).json()["capex_usd_million"] == 21.5
    row = client.get(f"/api/emissions/rows?project_id={p['id']}", headers=admin).json()[0]
    assert row["gwh"] == pytest.approx(5.9) and row["factor"] == 0.8 and row["factor_verified"] is True
    assert client.get(f"/api/risk/assessments?project_id={p['id']}", headers=admin).json()[0]["level"] == "Medium"

    perf = next(x for x in client.get("/api/performance?year=2025", headers=admin).json()["rows"] if x["project_name"] == "PLTS Workbook")
    # 2 bulan tercatat: target prorata 30 x 2/12 = 5 GWh; aktual 5,9 GWh
    assert perf["months_reported"] == 2 and perf["prorata_target_gwh"] == 5.0 and perf["achievement"] == pytest.approx(1.18)
    sched = client.get("/api/performance?year=2025", headers=admin).json()["schedule"]
    assert next(x for x in sched if x["project_name"] == "PLTS Workbook")["slip_days"] == 92
    inv = next(x for x in client.get("/api/investor?year=2025", headers=admin).json()["rows"] if x["jvc_name"] == "PT Uji Workbook")
    assert inv["dscr_flag"] == "act" and inv["cash_yield_pct"] == 5.0
    m = next(x for x in client.get("/api/esg-metrics?year=2025", headers=admin).json()["rows"] if x["project_name"] == "PLTS Workbook")
    assert m["ltifr"] == 10.0 and m["workforce_local"] == 15

    # unggah ulang berkas yang sama: memperbarui, tidak menggandakan
    r = client.post("/api/imports/workbook?dry_run=false", headers=admin, files=files(content)).json()
    assert r["committed"] is True and r["created"] == 0 and r["updated"] == 11


def test_enrichment_rbac_and_validation(client):
    viewer, pm, esg = (auth(client, f"{u}@plnnr.example") for u in ("viewer", "pm", "esg"))
    pid = next(p["id"] for p in client.get("/api/projects", headers=pm).json() if p["name"] == "PLTS Terapung Cirata")
    target = {"project_id": pid, "year": 2026, "target_gwh_rkap": 250, "p50_gwh": 252, "p90_gwh": 232}
    assert client.put("/api/targets", json=target, headers=viewer).status_code == 403
    assert client.put("/api/targets", json=target, headers=esg).status_code == 403
    assert client.put("/api/targets", json=target, headers=pm).status_code == 200
    assert client.put("/api/targets", json={**target, "p90_gwh": 300}, headers=pm).status_code == 422
    metric = {"project_id": pid, "year": 2026, "workforce_total": 10, "workforce_local": 12}
    assert client.put("/api/esg-metrics", json=metric, headers=pm).status_code == 403
    assert client.put("/api/esg-metrics", json=metric, headers=esg).status_code == 422
    inv = client.get("/api/investor?year=2025", headers=pm).json()
    assert inv["summary"]["covenant_breaches"] >= 1  # PT Nusantara Hidro Sumatera: DSCR 1,12 < 1,15
    dash = client.get("/api/dashboard?year=2026", headers=viewer).json()["kpis"]
    assert dash["months_reported"] < 12 and dash["yoy_like_for_like_pct"] is not None


def test_period_lock_freezes_reported_numbers(client):
    admin, esg, pm = (auth(client, f"{u}@plnnr.example") for u in ("admin", "esg", "pm"))
    assert client.post("/api/periods/2025/lock", json={}, headers=pm).status_code == 403
    r = client.post("/api/periods/2025/lock", json={}, headers=admin)
    assert r.status_code == 422 and "belum diverifikasi" in r.json()["detail"]

    factors = client.get("/api/emission-factors", headers=esg).json()
    for f in factors:
        body = {**f, "is_verified": True, "source": "Dokumen resmi uji, tabel 1"}
        assert client.put(f"/api/emission-factors/{f['id']}", json=body, headers=esg).status_code == 200
    before = client.get("/api/emissions/summary?year=2025", headers=esg).json()["totals"]["avoided_tco2e"]
    before_2026 = client.get("/api/emissions/summary?year=2026", headers=esg).json()["totals"]["avoided_tco2e"]
    assert client.post("/api/periods/2025/lock", json={"note": "SR 2025"}, headers=admin).status_code == 200

    # faktor emisi berubah setelah dikunci: 2025 tetap, 2026 ikut berubah
    for f in client.get("/api/emission-factors", headers=esg).json():
        client.put(f"/api/emission-factors/{f['id']}", json={**f, "factor_tco2_per_mwh": 0.5}, headers=esg)
    s2025 = client.get("/api/emissions/summary?year=2025", headers=esg).json()
    assert s2025["locked"] is True and s2025["totals"]["avoided_tco2e"] == before
    assert client.get("/api/emissions/summary?year=2026", headers=esg).json()["totals"]["avoided_tco2e"] < before_2026
    assert client.get("/api/dashboard?year=2025", headers=esg).json()["kpis"]["avoided_tco2e"] == before

    # data tahun terkunci tidak bisa diubah lewat jalur mana pun
    pid = next(p["id"] for p in client.get("/api/projects", headers=pm).json() if p["name"] == "PLTS Terapung Cirata")
    r = client.post("/api/production", json={"project_id": pid, "period_year": 2025, "period_month": 1, "gwh": 1}, headers=pm)
    assert r.status_code == 422 and "dikunci" in r.json()["detail"]
    assert client.put("/api/targets", json={"project_id": pid, "year": 2025, "p50_gwh": 1}, headers=pm).status_code == 409
    csv = "project_name,period_year,period_month,gwh\nPLTS Terapung Cirata,2025,1,1\n"
    r = client.post("/api/imports/production?dry_run=false", headers=pm, files={"file": ("p.csv", csv, "text/csv")}).json()
    assert r["committed"] is False and "dikunci" in r["errors"][0]["message"]

    # seluruh isi laporan beku: mengarsipkan proyek mengubah kapasitas terkini, bukan laporan 2025
    kpi = lambda y: client.get(f"/api/reports/esg-summary?year={y}", headers=pm).json()["kpis"][0]["value"]  # noqa: E731
    cap_2025, cap_2026 = kpi(2025), kpi(2026)
    sangir = next(p for p in client.get("/api/projects", headers=pm).json() if p["name"] == "PLTM Batang Sangir")
    assert client.put(f"/api/projects/{sangir['id']}", json={**sangir, "status": "Archived"}, headers=pm).status_code == 200
    assert kpi(2025) == cap_2025 and kpi(2026) == cap_2026 - sangir["capacity_mw"]
    assert client.get("/api/reports/esg-summary?year=2025", headers=pm).json()["locked"] is True
    assert client.get("/api/reports/esg.pdf?year=2025", headers=pm).content[:4] == b"%PDF"
    assert client.get("/api/reports/esg.xlsx?year=2025", headers=pm).content[:2] == b"PK"
    assert client.put(f"/api/projects/{sangir['id']}", json=sangir, headers=pm).status_code == 200

    assert client.post("/api/periods/2025/unlock", json={"note": "x"}, headers=admin).status_code == 422
    assert client.post("/api/periods/2025/unlock", json={"note": "Koreksi faktor emisi resmi"}, headers=admin).status_code == 200
    assert client.get("/api/emissions/summary?year=2025", headers=esg).json()["totals"]["avoided_tco2e"] < before
    actions = [a["action"] for a in client.get("/api/audit-logs?entity=reporting_period", headers=admin).json()]
    assert actions[:2] == ["unlock", "lock"]
