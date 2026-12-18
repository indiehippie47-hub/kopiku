import io
from datetime import timedelta

import pytest

from app import config
from app.services import now_wib
from tests.test_api import admin_headers, client, register  # noqa: F401

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


@pytest.fixture(autouse=True)
def tmp_uploads(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "UPLOAD_DIR", str(tmp_path))


def esok():
    return (now_wib().date() + timedelta(days=2)).isoformat()


def solong(client):
    items = client.get("/api/warkop?limit=100").json()["items"]
    return next(w for w in items if w["nama"] == "Warkop Solong Ulee Kareng")


def merchant_shop(client):
    h = register(client, "owner@example.com", "merchant", "Owner")
    r = client.post("/api/merchant/warkop", headers=h, json={
        "nama": "Kedai Uji", "kota": "Banda Aceh", "alamat": "Jl. Uji 1",
        "latitude": 5.55, "longitude": 95.32, "jam_buka": "08:00", "jam_tutup": "22:00"})
    assert r.status_code == 201, r.text
    return h, r.json()["id"]


def test_seed_flags_reservation(client):
    w = solong(client)
    assert w["terima_reservasi"] is True and w["jumlah_meja"] == 8


def test_slots_and_booking_flow(client):
    w = solong(client)
    s = client.get(f"/api/warkop/{w['id']}/slots", params={"tanggal": esok()}).json()
    assert s[0]["jam"] == "06:00" and s[-1]["jam"] == "22:00"
    h = register(client)
    r = client.post(f"/api/warkop/{w['id']}/reservations", headers=h,
                    json={"tanggal": esok(), "jam": "10:00", "jumlah_orang": 3})
    assert r.status_code == 201 and r.json()["status"] == "pending"
    s = {x["jam"]: x for x in client.get(f"/api/warkop/{w['id']}/slots", params={"tanggal": esok()}).json()}
    assert s["10:00"]["sisa"] == 7 and s["11:30"]["sisa"] == 7 and s["12:00"]["sisa"] == 8
    # duplikat ditolak
    r2 = client.post(f"/api/warkop/{w['id']}/reservations", headers=h,
                     json={"tanggal": esok(), "jam": "10:00", "jumlah_orang": 2})
    assert r2.status_code == 409
    # batalkan melepas meja
    assert client.post(f"/api/reservations/{r.json()['id']}/cancel", headers=h).status_code == 200
    s = {x["jam"]: x for x in client.get(f"/api/warkop/{w['id']}/slots", params={"tanggal": esok()}).json()}
    assert s["10:00"]["sisa"] == 8
    assert client.get("/api/users/me/reservations", headers=h).json()[0]["status"] == "cancelled"


def test_validation_rules(client):
    w = solong(client)
    h = register(client)
    url = f"/api/warkop/{w['id']}/reservations"
    assert client.post(url, json={"tanggal": esok(), "jam": "10:00", "jumlah_orang": 2}).status_code == 401
    bad = [
        {"tanggal": esok(), "jam": "10:15", "jumlah_orang": 2},          # bukan kelipatan 30
        {"tanggal": esok(), "jam": "23:30", "jumlah_orang": 2},          # lewat jam tutup
        {"tanggal": esok(), "jam": "10:00", "jumlah_orang": 0},
        {"tanggal": (now_wib().date() - timedelta(days=1)).isoformat(), "jam": "10:00", "jumlah_orang": 2},
        {"tanggal": (now_wib().date() + timedelta(days=90)).isoformat(), "jam": "10:00", "jumlah_orang": 2},
    ]
    for b in bad:
        assert client.post(url, headers=h, json=b).status_code == 422, b


def test_capacity_limit(client):
    h0, wid = merchant_shop(client)
    admin = admin_headers(client)
    client.put(f"/api/admin/warkop/{wid}/verify", headers=admin, json={"status": "approved"})
    assert client.put(f"/api/merchant/warkop/{wid}/reservasi", headers=h0,
                      json={"terima_reservasi": True, "jumlah_meja": 2}).status_code == 200
    ok = 0
    for i in range(3):
        h = register(client, f"u{i}@example.com", name=f"U{i}")
        r = client.post(f"/api/warkop/{wid}/reservations", headers=h,
                        json={"tanggal": esok(), "jam": "12:00", "jumlah_orang": 2})
        ok += r.status_code == 201
        if i == 2:
            assert r.status_code == 409
    assert ok == 2


def test_owner_decides_and_isolation(client):
    w = solong(client)
    h = register(client)
    r = client.post(f"/api/warkop/{w['id']}/reservations", headers=h,
                    json={"tanggal": esok(), "jam": "09:00", "jumlah_orang": 2}).json()
    other = register(client, "lain@example.com", "merchant", "Lain")
    # merchant lain tidak melihat / mengubah
    assert client.get("/api/merchant/reservations", headers=other).json() == []
    assert client.post(f"/api/merchant/reservations/{r['id']}/status", headers=other,
                       json={"status": "confirmed"}).status_code == 404
    # user lain tidak bisa membatalkan
    assert client.post(f"/api/reservations/{r['id']}/cancel", headers=other).status_code == 404
    # user biasa ditolak endpoint merchant
    assert client.get("/api/merchant/reservations", headers=h).status_code == 403
    adm = admin_headers(client)
    assert client.post(f"/api/merchant/reservations/{r['id']}/status", headers=adm,
                       json={"status": "confirmed"}).json()["status"] == "confirmed"


def test_menu_upload_rules(client):
    h, wid = merchant_shop(client)
    up = lambda data, name="menu.png", hh=h: client.post(
        f"/api/merchant/warkop/{wid}/menu", headers=hh,
        files={"file": (name, io.BytesIO(data), "image/png")}, data={"caption": "Kopi"})
    r = up(PNG)
    assert r.status_code == 201 and r.json()["url"].startswith("/uploads/")
    import os
    assert os.path.exists(os.path.join(config.UPLOAD_DIR, r.json()["url"].split("/")[-1]))
    # menyamar sebagai gambar (nama .png tapi isi bukan gambar) / SVG
    assert up(b"<svg onload=alert(1)></svg>").status_code == 415
    assert up(b"MZ" + b"\x00" * 50, "evil.png").status_code == 415
    assert up(b"").status_code == 422
    assert up(PNG + b"\x00" * (config.MAX_UPLOAD_MB * 1024 * 1024)).status_code == 413
    # bukan pemilik
    other = register(client, "x@example.com", "merchant", "Xavier")
    assert up(PNG, hh=other).status_code == 404
    # menu publik hanya untuk warkop yang disetujui
    assert client.get(f"/api/warkop/{wid}/menu").status_code == 404
    client.put(f"/api/admin/warkop/{wid}/verify", headers=admin_headers(client), json={"status": "approved"})
    assert len(client.get(f"/api/warkop/{wid}/menu").json()) == 1
    # hapus
    mid = r.json()["id"]
    assert client.delete(f"/api/merchant/warkop/{wid}/menu/{mid}", headers=h).status_code == 204
    assert client.get(f"/api/warkop/{wid}/menu").json() == []


def test_reservation_setting_keeps_verification(client):
    h, wid = merchant_shop(client)
    client.put(f"/api/admin/warkop/{wid}/verify", headers=admin_headers(client), json={"status": "approved"})
    client.put(f"/api/merchant/warkop/{wid}/reservasi", headers=h, json={"terima_reservasi": True, "jumlah_meja": 4})
    assert client.get(f"/api/warkop/{wid}").json()["status_verifikasi"] == "approved"
