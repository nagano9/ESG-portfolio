"""Maker-checker, target musiman, peringatan, dan pengamanan login."""
import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app
from app.routers import auth as auth_router

PASSWORD = "PlnNR#2026"


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture
def approval(monkeypatch):
    monkeypatch.setattr(get_settings(), "approval_required", True)


def login(client, user: str, password: str = PASSWORD) -> dict:
    r = client.post("/api/auth/login", data={"username": f"{user}@plnnr.example", "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def pending(client, h) -> list[dict]:
    return client.get("/api/approvals", headers=h).json()["items"]


def test_maker_checker_emission_factor(client, approval):
    esg, admin, pm = login(client, "esg"), login(client, "admin"), login(client, "pm")
    before = client.get("/api/emissions/summary?year=2024", headers=esg).json()["totals"]["avoided_tco2e"]
    body = {"grid_system": "Jamali", "year": 2024, "factor_tco2_per_mwh": 0.5, "source": "Uji maker-checker", "is_verified": False}

    r = client.post("/api/emission-factors", json=body, headers=esg)
    assert r.status_code == 202 and r.json()["pending"] is True
    rid = r.json()["request_id"]
    # belum berlaku sampai disetujui
    assert client.get("/api/emissions/summary?year=2024", headers=esg).json()["totals"]["avoided_tco2e"] == before
    item = next(i for i in pending(client, esg) if i["id"] == rid)
    assert item["can_review"] is False and item["can_cancel"] is True  # pengaju tidak boleh menyetujui sendiri
    assert client.post(f"/api/approvals/{rid}/approve", json={}, headers=esg).status_code == 403
    assert client.post(f"/api/approvals/{rid}/approve", json={}, headers=pm).status_code == 403  # peran tak berwenang
    assert next(i for i in pending(client, admin) if i["id"] == rid)["can_review"] is True

    assert client.post(f"/api/approvals/{rid}/approve", json={"note": "sesuai dokumen"}, headers=admin).status_code == 200
    after = client.get("/api/emissions/summary?year=2024", headers=esg).json()["totals"]["avoided_tco2e"]
    assert after < before
    assert client.post(f"/api/approvals/{rid}/approve", json={}, headers=admin).status_code == 409  # sudah diproses
    logs = client.get("/api/audit-logs?entity=change_request", headers=admin).json()
    assert [l["action"] for l in logs[:2]] == ["approve", "request"] and logs[0]["user_email"] == "admin@plnnr.example"
    # entri perubahan data dicatat atas nama pengaju
    assert client.get("/api/audit-logs?entity=emission_factor", headers=admin).json()[0]["user_email"] == "esg@plnnr.example"

    # admin pun tidak bisa menyetujui pengajuannya sendiri; ESG menolak dengan alasan
    fid = next(f["id"] for f in client.get("/api/emission-factors", headers=admin).json() if f["year"] == 2024)
    r = client.delete(f"/api/emission-factors/{fid}", headers=admin)
    assert r.status_code == 202
    rid2 = r.json()["request_id"]
    assert client.post(f"/api/approvals/{rid2}/approve", json={}, headers=admin).status_code == 403
    assert client.post(f"/api/approvals/{rid2}/reject", json={"note": ""}, headers=esg).status_code == 422
    assert client.post(f"/api/approvals/{rid2}/approve", json={}, headers=esg).status_code == 200
    assert client.get("/api/emissions/summary?year=2024", headers=esg).json()["totals"]["avoided_tco2e"] == before


def test_maker_checker_production_and_project_delete(client, approval):
    pm, admin = login(client, "pm"), login(client, "admin")
    cirata = next(p for p in client.get("/api/projects", headers=pm).json() if p["name"] == "PLTS Terapung Cirata")
    # validasi tetap langsung: pengaju tahu saat itu juga bila datanya salah
    bad = {"project_id": cirata["id"], "period_year": 2026, "period_month": 12, "gwh": 9999}
    assert client.post("/api/production", json=bad, headers=pm).status_code == 422
    assert client.post("/api/production", json={**bad, "gwh": 21.0}, headers=pm).status_code == 422  # tanpa sumber dokumen
    good = {**bad, "gwh": 21.0, "source_ref": "Laporan operasi Des 2026.pdf"}
    r = client.post("/api/production", json=good, headers=pm)
    assert r.status_code == 202
    assert not any(x["period_month"] == 12 for x in client.get(f"/api/production?project_id={cirata['id']}&year=2026", headers=pm).json())
    # pengaju membatalkan sendiri
    assert client.post(f"/api/approvals/{r.json()['request_id']}/cancel", headers=pm).status_code == 200

    csv = "project_name,period_year,period_month,gwh,sumber_dokumen\nPLTS Terapung Cirata,2026,12,20.5,Laporan Des 2026.pdf\n"
    r = client.post("/api/imports/production?dry_run=false", headers=pm, files={"file": ("p.csv", csv, "text/csv")}).json()
    assert r["pending"] is True and r["committed"] is False
    assert client.post(f"/api/approvals/{r['request_id']}/approve", json={}, headers=admin).status_code == 200
    recs = client.get(f"/api/production?project_id={cirata['id']}&year=2026", headers=pm).json()
    dec = next(x for x in recs if x["period_month"] == 12)
    assert dec["gwh"] == 20.5
    # hapus catatan produksi juga lewat persetujuan (sekaligus mengembalikan data uji)
    r = client.delete(f"/api/production/{dec['id']}", headers=pm)
    assert r.status_code == 202
    assert client.post(f"/api/approvals/{r.json()['request_id']}/approve", json={}, headers=admin).status_code == 200
    assert not any(x["period_month"] == 12 for x in client.get(f"/api/production?project_id={cirata['id']}&year=2026", headers=pm).json())

    # hapus proyek: tidak terjadi sebelum disetujui; pengajuan basi ditolak saat diterapkan
    jvc = client.get("/api/jvcs", headers=pm).json()[0]["id"]
    new = client.post("/api/projects", headers=pm, json={"name": "PLTS Sementara", "jvc_id": jvc, "province": "Bali", "technology": "Solar PV", "capacity_mw": 5, "status": "Development"}).json()
    r1 = client.delete(f"/api/projects/{new['id']}", headers=pm)
    r2 = client.delete(f"/api/projects/{new['id']}", headers=pm)
    assert r1.status_code == r2.status_code == 202
    assert client.get(f"/api/projects/{new['id']}", headers=pm).status_code == 200
    assert client.post(f"/api/approvals/{r1.json()['request_id']}/approve", json={}, headers=admin).status_code == 200
    assert client.get(f"/api/projects/{new['id']}", headers=pm).status_code == 404
    stale = client.post(f"/api/approvals/{r2.json()['request_id']}/approve", json={}, headers=admin)
    assert stale.status_code == 409 and "tidak dapat diterapkan" in stale.json()["detail"]
    assert client.post(f"/api/approvals/{r2.json()['request_id']}/reject", json={"note": "sudah dihapus"}, headers=admin).status_code == 200


def test_seasonal_prorata_and_monthly_targets(client):
    pm = login(client, "pm")
    row = lambda: next(r for r in client.get("/api/performance?year=2026", headers=pm).json()["rows"] if r["project_name"] == "PLTS IKN Nusantara")  # noqa: E731
    r = row()
    # IKN punya 12 bulan aktual 2025 -> target 2026 diprorata dengan profil musimannya, bukan linier
    assert r["prorata_method"] == "profil musiman 2025" and r["months_reported"] == 10
    assert r["prorata_target_gwh"] != pytest.approx(r["target_gwh"] * 10 / 12, abs=1e-3)
    pid = r["project_id"]
    monthly = [5, 5, 6, 6, 6, 7, 7, 7, 7, 7, 6, 6]  # jumlah 75 = RKAP
    bad = client.put("/api/targets", headers=pm, json={"project_id": pid, "year": 2026, "target_gwh_rkap": 75, "monthly_gwh": [1] * 12})
    assert bad.status_code == 422 and "5%" in bad.text
    assert client.put("/api/targets", headers=pm, json={"project_id": pid, "year": 2026, "target_gwh_rkap": 75, "p50_gwh": 75.8, "p90_gwh": 69.7, "monthly_gwh": monthly}).status_code == 200
    r = row()
    assert r["prorata_method"] == "target bulanan" and r["prorata_target_gwh"] == pytest.approx(sum(monthly[:10]))


def test_alerts(client):
    a = client.get("/api/alerts", headers=login(client, "pm")).json()
    cats = {x["category"] for x in a["alerts"]}
    assert {"Kovenan", "Jadwal", "Risiko iklim"} <= cats
    assert a["alerts"][0]["severity"] == "act" and a["act"] + a["watch"] == len(a["alerts"])


def test_financial_history(client):
    pm = login(client, "pm")
    pid = next(p["id"] for p in client.get("/api/projects", headers=pm).json() if p["name"] == "PLTS Terapung Cirata")
    cur = client.get(f"/api/projects/{pid}/financial", headers=pm).json()
    n = len(client.get(f"/api/projects/{pid}/financial/history", headers=pm).json())
    assert client.put(f"/api/projects/{pid}/financial", headers=pm, json={**cur, "project_irr_pct": 10.4}).status_code == 200
    hist = client.get(f"/api/projects/{pid}/financial/history", headers=pm).json()
    assert len(hist) == n + 1 and hist[0]["values"]["project_irr_pct"] == cur["project_irr_pct"] and hist[0]["recorded_by"] == "pm@plnnr.example"
    client.put(f"/api/projects/{pid}/financial", headers=pm, json={**cur, "project_irr_pct": 10.4})  # tanpa perubahan
    assert len(client.get(f"/api/projects/{pid}/financial/history", headers=pm).json()) == n + 1


def test_change_password_and_login_lockout(client):
    h = login(client, "viewer")
    assert client.post("/api/auth/change-password", headers=h, json={"current_password": "salah", "new_password": "BaruSekali#1"}).status_code == 422
    import time

    time.sleep(1.1)  # iat berpresisi detik: pastikan token lama benar-benar lebih tua
    r = client.post("/api/auth/change-password", headers=h, json={"current_password": PASSWORD, "new_password": "BaruSekali#1"})
    assert r.status_code == 200
    new = {"Authorization": f"Bearer {r.json()['access_token']}"}
    assert client.get("/api/auth/me", headers=h).status_code == 401      # sesi lama diakhiri
    assert client.get("/api/auth/me", headers=new).status_code == 200    # sesi ini lanjut
    login(client, "viewer", "BaruSekali#1")
    assert client.post("/api/auth/change-password", headers=new, json={"current_password": "BaruSekali#1", "new_password": PASSWORD}).status_code == 200

    auth_router._FAILS.clear()
    for _ in range(5):
        assert client.post("/api/auth/login", data={"username": "viewer@plnnr.example", "password": "x"}).status_code == 401
    # kata sandi benar pun ditolak selama terkunci
    assert client.post("/api/auth/login", data={"username": "viewer@plnnr.example", "password": PASSWORD}).status_code == 429
    auth_router._FAILS.clear()
    login(client, "viewer")


def test_sensitive_project_change_needs_approval(client, approval):
    pm, admin = login(client, "pm"), login(client, "admin")
    p = next(x for x in client.get("/api/projects", headers=pm).json() if x["name"] == "PLTS IKN Nusantara")
    before = client.get(f"/api/emissions/rows?project_id={p['id']}&year=2025", headers=pm).json()[0]
    # perubahan biasa (kabupaten) langsung berlaku
    r = client.put(f"/api/projects/{p['id']}", headers=pm, json={**p, "regency": "Kabupaten PPU"})
    assert r.status_code == 200 and r.json()["regency"] == "Kabupaten PPU"
    # mengganti sistem grid = mengganti faktor emisi -> harus disetujui
    r = client.put(f"/api/projects/{p['id']}", headers=pm, json={**p, "grid_system": "Jamali"})
    assert r.status_code == 202
    assert client.get(f"/api/emissions/rows?project_id={p['id']}&year=2025", headers=pm).json()[0]["factor"] == before["factor"]
    rid = r.json()["request_id"]
    item = next(i for i in pending(client, admin) if i["id"] == rid)
    assert item["changes"]["grid_system"] == {"dari": "Kalimantan", "ke": "Jamali"}
    assert client.post(f"/api/approvals/{rid}/approve", json={}, headers=admin).status_code == 200
    assert client.get(f"/api/emissions/rows?project_id={p['id']}&year=2025", headers=pm).json()[0]["factor_grid"] == "Jamali"
    # kembalikan (diajukan admin, disetujui PM)
    r = client.put(f"/api/projects/{p['id']}", headers=admin, json={**p, "regency": p["regency"]})
    assert client.post(f"/api/approvals/{r.json()['request_id']}/approve", json={}, headers=pm).status_code == 200

    # impor CSV proyek juga tidak bisa lagi mengubah porsi ekuitas diam-diam
    csv = f"name,jvc_name,province,technology,capacity_mw,status,cod_date,equity_share_pct,grid_system\n{p['name']},{p['jvc_name']},{p['province']},Solar PV,50,Operation,2024-12-01,99,Kalimantan\n"
    r = client.post("/api/imports/projects?dry_run=false", headers=pm, files={"file": ("p.csv", csv, "text/csv")}).json()
    assert r["pending"] is True
    assert client.get(f"/api/projects/{p['id']}", headers=pm).json()["equity_share_pct"] == 51
    assert client.post(f"/api/approvals/{r['request_id']}/reject", json={"note": "ekuitas salah"}, headers=admin).status_code == 200


def test_locked_period_blocks_delete_and_archive_keeps_history(client):
    from app.database import SessionLocal
    from app.models import ReportingPeriod

    pm = login(client, "pm")
    p = next(x for x in client.get("/api/projects", headers=pm).json() if x["name"] == "PLTM Batang Sangir")
    rows_2022 = client.get("/api/emissions/rows?year=2022", headers=pm).json()
    with SessionLocal() as db:  # kunci 2022 langsung (alur kunci penuh diuji di test_core)
        db.add(ReportingPeriod(year=2022, locked_by="uji", snapshot={"rows": rows_2022, "totals": {}}))
        db.commit()
    try:
        r = client.delete(f"/api/projects/{p['id']}", headers=pm)
        assert r.status_code == 422 and "Diarsipkan" in r.json()["detail"]
        mw = client.get("/api/dashboard", headers=pm).json()["kpis"]["operational_mw"]
        assert client.put(f"/api/projects/{p['id']}", headers=pm, json={**p, "status": "Archived"}).status_code == 200
        dash = client.get("/api/dashboard", headers=pm).json()
        assert dash["kpis"]["operational_mw"] == mw - p["capacity_mw"] and all(x["name"] != p["name"] for x in dash["projects"])
        # riwayat emisi dan produksi tetap utuh
        assert client.get(f"/api/emissions/rows?project_id={p['id']}&year=2025", headers=pm).json()
        assert client.put(f"/api/projects/{p['id']}", headers=pm, json=p).status_code == 200
    finally:
        with SessionLocal() as db:
            db.query(ReportingPeriod).filter(ReportingPeriod.year == 2022).delete()
            db.commit()


def test_attachments(client):
    pm, esg, viewer, admin = (login(client, u) for u in ("pm", "esg", "viewer", "admin"))
    pid = client.get("/api/projects", headers=pm).json()[0]["id"]
    up = lambda h, name, data=b"%PDF-1.4 isi": client.post("/api/attachments", headers=h, data={"entity": "project", "entity_id": str(pid), "note": "Laporan operasi"}, files={"file": (name, data, "application/pdf")})  # noqa: E731
    assert up(viewer, "a.pdf").status_code == 403
    assert up(pm, "skrip.exe").status_code == 422
    assert up(pm, "kosong.pdf", b"").status_code == 422
    r = up(pm, "../../laporan okt.pdf")
    assert r.status_code == 201 and r.json()["filename"] == "laporan okt.pdf"  # nama dibersihkan dari path
    aid = r.json()["id"]
    assert [a["id"] for a in client.get(f"/api/attachments?entity=project&entity_id={pid}", headers=viewer).json()] == [aid]
    d = client.get(f"/api/attachments/{aid}", headers=viewer)
    assert d.content == b"%PDF-1.4 isi" and d.headers["content-type"] == "application/octet-stream" and "attachment" in d.headers["content-disposition"]
    assert client.delete(f"/api/attachments/{aid}", headers=esg).status_code == 403  # bukan pengunggah
    assert client.delete(f"/api/attachments/{aid}", headers=admin).status_code == 204


def test_completeness_and_revenue(client):
    from datetime import date

    from app.database import SessionLocal
    from app.routers.evidence import build_completeness

    with SessionLocal() as db:
        now = build_completeness(db, 2026, today=date(2026, 11, 27))
        later = build_completeness(db, 2026, today=date(2026, 12, 5))
    cirata = next(r for r in now["rows"] if r["project_name"] == "PLTS Terapung Cirata")
    assert now["missing_total"] == 0 and cirata["cells"][10]["state"] == "not_due" and cirata["cells"][9]["state"] == "reported"
    assert later["missing_total"] == 3 and next(r for r in later["rows"] if r["project_name"] == "PLTS Terapung Cirata")["cells"][10]["state"] == "missing"

    t = client.get("/api/production/trend?year=2025", headers=login(client, "viewer")).json()
    sangir = next(r for r in t["by_project"] if r["project_name"] == "PLTM Batang Sangir")
    assert sangir["tariff_currency"] == "IDR" and t["usd_idr"] == 16300
    assert sangir["revenue_idr_billion"] == pytest.approx(sangir["gwh"] * 1180 / 1000, abs=0.01)
    assert sangir["revenue_usd_million"] == pytest.approx(sangir["gwh"] * 1180 / 16300, abs=0.01)
    cirata = next(r for r in t["by_project"] if r["project_name"] == "PLTS Terapung Cirata")
    assert cirata["revenue_usd_million"] == pytest.approx(cirata["gwh"] * 5.82 / 100, abs=0.01) and cirata["availability_pct"] is not None


def test_email_notifications(client, approval, monkeypatch):
    from app.services import notify

    sent = []
    monkeypatch.setattr(get_settings(), "smtp_host", "smtp.uji")
    monkeypatch.setattr(notify, "_dispatch", lambda msg: sent.append((msg["To"], msg["Subject"])))
    esg, admin = login(client, "esg"), login(client, "admin")
    sid = client.get("/api/scope-assumptions", headers=esg).json()[0]
    r = client.put(f"/api/scope-assumptions/{sid['id']}", headers=esg, json={**sid, "scope1_tco2e_per_gwh": 0.4})
    assert r.status_code == 202 and sent == [("admin@plnnr.example", "[Green Portfolio] Pengajuan menunggu persetujuan Anda")]
    client.post(f"/api/approvals/{r.json()['request_id']}/reject", json={"note": "belum ada dasar"}, headers=admin)
    assert sent[-1] == ("esg@plnnr.example", "[Green Portfolio] Pengajuan Anda ditolak")


def test_production_refuses_default_secret():
    from app.config import Settings

    Settings(environment="development").assert_safe()
    with pytest.raises(RuntimeError):
        Settings(environment="production", secret_key="ganti-dengan-secret-acak-minimal-32-karakter").assert_safe()
    Settings(environment="production", secret_key="k" * 40, seed_user_password="SandiLain#9").assert_safe()


def test_read_access_limits(client):
    viewer, esg, pm = login(client, "viewer"), login(client, "esg"), login(client, "pm")
    assert client.get("/api/approvals", headers=viewer).status_code == 403
    assert client.get("/api/investor", headers=viewer).status_code == 403
    assert client.get("/api/investor", headers=esg).status_code == 403
    assert client.get("/api/investor", headers=pm).status_code == 200
    assert client.get("/api/auth/me", headers=viewer).json()["can_view_investor"] is False
    assert client.get("/api/auth/me", headers=pm).json()["can_view_investor"] is True
    assert not any(a["category"] == "Kovenan" for a in client.get("/api/alerts", headers=viewer).json()["alerts"])
    import io

    from openpyxl import load_workbook

    sheets = lambda h: load_workbook(io.BytesIO(client.get("/api/reports/esg.xlsx?year=2025", headers=h).content)).sheetnames  # noqa: E731
    assert "Investor JVC" in sheets(pm) and "Investor JVC" not in sheets(viewer)


def test_approval_does_not_overwrite_later_edits(client, approval):
    pm, admin = login(client, "pm"), login(client, "admin")
    p = next(x for x in client.get("/api/projects", headers=pm).json() if x["name"] == "PLTS IKN Nusantara")
    r = client.put(f"/api/projects/{p['id']}", headers=pm, json={**p, "equity_share_pct": 60})
    assert r.status_code == 202
    item = next(i for i in pending(client, admin) if i["id"] == r.json()["request_id"])
    assert set(item["changes"]) == {"equity_share_pct"}  # hanya kolom yang diubah
    # perubahan lain dibuat setelah pengajuan, lalu pengajuan disetujui: keduanya harus bertahan
    assert client.put(f"/api/projects/{p['id']}", headers=pm, json={**p, "regency": "Diubah Setelah Pengajuan"}).status_code == 200
    assert client.post(f"/api/approvals/{item['id']}/approve", json={}, headers=admin).status_code == 200
    after = client.get(f"/api/projects/{p['id']}", headers=pm).json()
    assert after["equity_share_pct"] == 60 and after["regency"] == "Diubah Setelah Pengajuan"

    # dua pengajuan atas kolom yang sama: yang kedua menjadi basi setelah yang pertama disetujui
    r1 = client.put(f"/api/projects/{p['id']}", headers=pm, json={**after, "equity_share_pct": 51})
    r2 = client.put(f"/api/projects/{p['id']}", headers=pm, json={**after, "equity_share_pct": 55})
    assert client.post(f"/api/approvals/{r1.json()['request_id']}/approve", json={}, headers=admin).status_code == 200
    stale = client.post(f"/api/approvals/{r2.json()['request_id']}/approve", json={}, headers=admin)
    assert stale.status_code == 409 and "sudah berubah sejak pengajuan" in stale.json()["detail"]
    client.post(f"/api/approvals/{r2.json()['request_id']}/reject", json={"note": "basi"}, headers=admin)
    monkey = client.put(f"/api/projects/{p['id']}", headers=pm, json={**p, "equity_share_pct": 51})  # kembalikan kabupaten (langsung)
    assert monkey.status_code == 200 and monkey.json()["regency"] == p["regency"]


def test_production_refuses_example_seed_password():
    from app.config import Settings

    with pytest.raises(RuntimeError):
        Settings(environment="production", secret_key="k" * 40, seed_on_startup=True, seed_user_password="PlnNR#2026").assert_safe()
    Settings(environment="production", secret_key="k" * 40, seed_on_startup=False).assert_safe()
