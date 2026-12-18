import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.seed import seed
from app.services import haversine_km, is_open

BANDA = {"lat": 5.5483, "lng": 95.3238}


@pytest.fixture()
def client():
    engine = create_engine(
        "sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)
    with Session() as db:
        seed(db, demo_reviews=True)

    def override():
        db = Session()
        try:
            yield db
        finally:
            db.close()

    app.dependency_overrides[get_db] = override
    with TestClient(app) as c:  # lifespan memakai engine asli; abaikan, data uji ada di override
        yield c
    app.dependency_overrides.clear()


def register(client, email="budi@example.com", role="user", name="Budi"):
    r = client.post("/api/auth/register", json={
        "name": name, "email": email, "password": "rahasia-123", "role": role})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def admin_headers(client):
    r = client.post("/api/auth/login", json={"email": "admin@kopiku.local", "password": "ChangeMe-Admin-123"})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


# ---------- pencarian & filter ----------
def test_list_has_ten_shops(client):
    r = client.get("/api/warkop?limit=100")
    assert r.status_code == 200
    assert r.json()["total"] == 10
    kota = {w["kota"] for w in r.json()["items"]}
    assert kota == {"Banda Aceh", "Aceh Besar"}


def test_facility_filter_requires_all(client):
    r = client.get("/api/warkop?facilities=wifi,colokan,ac")
    names = {w["nama"] for w in r.json()["items"]}
    assert names == {"Morning Mama", "3in1 Coffee"}


def test_filters_combine_and_sort_by_distance(client):
    r = client.get("/api/warkop", params={**BANDA, "sort_by": "distance", "kota": "Banda Aceh"})
    d = [w["jarak_km"] for w in r.json()["items"]]
    assert d == sorted(d) and all(x is not None for x in d)


def test_nearby_radius(client):
    near = client.get("/api/warkop/nearby", params={**BANDA, "radius": 3}).json()
    far = client.get("/api/warkop/nearby", params={**BANDA, "radius": 50}).json()
    assert near["total"] < far["total"] == 10
    assert all(w["jarak_km"] <= 3 for w in near["items"])


def test_distance_sort_needs_position(client):
    assert client.get("/api/warkop?sort_by=distance").status_code == 422


def test_search_and_like_escape(client):
    assert [w["nama"] for w in client.get("/api/warkop/search?q=solong").json()] == ["Warkop Solong Ulee Kareng"]
    assert client.get("/api/warkop/search?q=%25").json() == []  # '%' bukan wildcard


def test_price_and_rating_filters(client):
    cheap = client.get("/api/warkop?price_max=6000").json()["items"]
    assert cheap and all(w["harga_min"] <= 6000 for w in cheap)
    good = client.get("/api/warkop?min_rating=4.5").json()["items"]
    assert all(w["rating"] >= 4.5 for w in good)


def test_detail_counts_views_and_404(client):
    a = client.get("/api/warkop/1").json()["views"]
    b = client.get("/api/warkop/1").json()["views"]
    assert b == a + 1
    assert client.get("/api/warkop/9999").status_code == 404
    assert client.get("/api/warkop/1/photos").json() == []  # seed tanpa foto palsu


# ---------- jam buka ----------
def test_is_open_overnight_and_24h(client):
    from datetime import datetime
    from app.services import WIB
    from app.models import Warkop

    w = Warkop(jam_buka="20:00", jam_tutup="02:00", buka_24_jam=False)
    assert is_open(w, datetime(2026, 10, 30, 23, 0, tzinfo=WIB))
    assert is_open(w, datetime(2026, 10, 31, 1, 0, tzinfo=WIB))
    assert not is_open(w, datetime(2026, 10, 30, 12, 0, tzinfo=WIB))
    assert is_open(Warkop(jam_buka="00:00", jam_tutup="00:00", buka_24_jam=True))


def test_haversine_sanity():
    assert haversine_km(5.55, 95.32, 5.55, 95.32) == 0
    assert 110 < haversine_km(5.0, 95.0, 6.0, 95.0) < 112


# ---------- auth ----------
def test_register_login_refresh_me(client):
    h = register(client)
    assert client.get("/api/users/me", headers=h).json()["email"] == "budi@example.com"
    assert client.post("/api/auth/register", json={
        "name": "X", "email": "budi@example.com", "password": "rahasia-123"}).status_code in (409, 422)
    login = client.post("/api/auth/login", json={"email": "BUDI@example.com", "password": "rahasia-123"})
    assert login.status_code == 200
    ref = client.post("/api/auth/refresh", json={"refresh_token": login.json()["refresh_token"]})
    assert ref.status_code == 200
    # refresh token tidak boleh dipakai sebagai access token
    bad = {"Authorization": f"Bearer {login.json()['refresh_token']}"}
    assert client.get("/api/users/me", headers=bad).status_code == 401
    assert client.post("/api/auth/login", json={"email": "budi@example.com", "password": "salah"}).status_code == 401


def test_cannot_self_register_as_admin(client):
    r = client.post("/api/auth/register", json={
        "name": "Eve", "email": "eve@example.com", "password": "rahasia-123", "role": "admin"})
    assert r.status_code == 422


def test_password_validation(client):
    r = client.post("/api/auth/register", json={"name": "Ani", "email": "ani@example.com", "password": "pendek"})
    assert r.status_code == 422


# ---------- favorit & ulasan ----------
def test_favorites_flow(client):
    h = register(client)
    assert client.get("/api/users/me/favorites", headers=h).json() == []
    assert client.put("/api/users/me/favorites/1", headers=h).status_code == 204
    assert client.put("/api/users/me/favorites/1", headers=h).status_code == 204  # idempoten
    assert client.get("/api/users/me/favorites/ids", headers=h).json() == [1]
    assert len(client.get("/api/users/me/favorites", headers=h).json()) == 1
    assert client.delete("/api/users/me/favorites/1", headers=h).status_code == 204
    assert client.get("/api/users/me/favorites/ids", headers=h).json() == []
    assert client.put("/api/users/me/favorites/1").status_code == 401


def test_review_updates_rating_and_upsert(client):
    h = register(client)
    before = client.get("/api/warkop/1").json()
    r = client.post("/api/warkop/1/reviews", json={"rating": 1, "komentar": "kurang"}, headers=h)
    assert r.status_code == 201
    after = client.get("/api/warkop/1").json()
    assert after["jumlah_ulasan"] == before["jumlah_ulasan"] + 1
    assert after["rating"] < before["rating"]
    again = client.post("/api/warkop/1/reviews", json={"rating": 5, "komentar": "ralat"}, headers=h)
    assert again.status_code == 200
    assert client.get("/api/warkop/1").json()["jumlah_ulasan"] == after["jumlah_ulasan"]
    page = client.get("/api/warkop/1/reviews").json()
    assert page["total"] == after["jumlah_ulasan"] and sum(page["distribusi"].values()) == page["total"]
    assert client.post("/api/warkop/1/reviews", json={"rating": 6}, headers=h).status_code == 422
    assert client.post("/api/warkop/1/reviews", json={"rating": 5}).status_code == 401


# ---------- merchant & admin ----------
NEW_SHOP = {
    "nama": "Kopi Baru", "kota": "Banda Aceh", "alamat": "Jl. Contoh No. 1", "latitude": 5.55,
    "longitude": 95.32, "jam_buka": "08:00", "jam_tutup": "22:00", "harga_min": 10000,
    "harga_max": 30000, "fasilitas": ["wifi", "colokan"],
}


def test_merchant_register_verify_reply_and_report(client):
    owner = register(client, "owner@example.com", "merchant", "Pak Owner")
    visitor = register(client, "tamu@example.com", "user", "Tamu")
    assert client.post("/api/merchant/warkop", json=NEW_SHOP, headers=visitor).status_code == 403

    created = client.post("/api/merchant/warkop", json=NEW_SHOP, headers=owner)
    assert created.status_code == 201
    wid = created.json()["id"]
    assert created.json()["status_verifikasi"] == "pending"
    assert client.get(f"/api/warkop/{wid}").status_code == 404  # belum tampil publik

    admin = admin_headers(client)
    assert client.put(f"/api/admin/warkop/{wid}/verify", json={"status": "approved"}, headers=owner).status_code == 403
    assert [w["id"] for w in client.get("/api/admin/warkop?status=pending", headers=admin).json()] == [wid]
    assert client.put(f"/api/admin/warkop/{wid}/verify", json={"status": "approved"}, headers=admin).status_code == 200
    assert client.get(f"/api/warkop/{wid}").status_code == 200

    rev = client.post(f"/api/warkop/{wid}/reviews", json={"rating": 2, "komentar": "kasar"}, headers=visitor).json()
    other = register(client, "lain@example.com")
    assert client.post(f"/api/reviews/{rev['id']}/reply", json={"balasan": "x"}, headers=other).status_code == 403
    rep = client.post(f"/api/reviews/{rev['id']}/reply", json={"balasan": "Terima kasih masukannya"}, headers=owner)
    assert rep.status_code == 200 and rep.json()["balasan"]

    assert client.post(f"/api/reviews/{rev['id']}/report", json={"alasan": "bahasa kasar"}, headers=other).status_code == 201
    assert client.post(f"/api/reviews/{rev['id']}/report", json={"alasan": "bahasa kasar"}, headers=other).status_code == 409
    reports = client.get("/api/admin/reports", headers=admin).json()
    assert len(reports) == 1
    assert client.put(f"/api/admin/reports/{reports[0]['id']}", json={"action": "hide"}, headers=admin).status_code == 200
    assert client.get(f"/api/warkop/{wid}").json()["jumlah_ulasan"] == 0  # ulasan tersembunyi tak dihitung

    stats = client.get(f"/api/merchant/warkop/{wid}/stats", headers=owner).json()
    assert stats["views"] >= 1
    # merchant lain tidak boleh menyentuh warkop ini
    intruder = register(client, "intruder@example.com", "merchant")
    assert client.put(f"/api/merchant/warkop/{wid}", json={"nama": "Dibajak"}, headers=intruder).status_code == 404


def test_merchant_validation_and_unknown_facility(client):
    owner = register(client, "o2@example.com", "merchant")
    bad = {**NEW_SHOP, "harga_min": 50000, "harga_max": 1000}
    assert client.post("/api/merchant/warkop", json=bad, headers=owner).status_code == 422
    bad = {**NEW_SHOP, "fasilitas": ["kolam-renang"]}
    assert client.post("/api/merchant/warkop", json=bad, headers=owner).status_code == 422
    bad = {**NEW_SHOP, "latitude": 123}
    assert client.post("/api/merchant/warkop", json=bad, headers=owner).status_code == 422


def test_admin_facilities_crud_and_deactivate(client):
    admin = admin_headers(client)
    f = client.post("/api/admin/facilities", json={"slug": "toilet", "nama": "Toilet"}, headers=admin)
    assert f.status_code == 201
    assert client.post("/api/admin/facilities", json={"slug": "toilet", "nama": "Toilet"}, headers=admin).status_code == 409
    assert client.put(f"/api/admin/facilities/{f.json()['id']}", json={"slug": "toilet", "nama": "Toilet Bersih"},
                      headers=admin).json()["nama"] == "Toilet Bersih"
    assert client.delete(f"/api/admin/facilities/{f.json()['id']}", headers=admin).status_code == 204

    user_h = register(client)
    uid = client.get("/api/users/me", headers=user_h).json()["id"]
    assert client.put(f"/api/admin/users/{uid}/deactivate", headers=user_h).status_code == 403
    assert client.put(f"/api/admin/users/{uid}/deactivate", headers=admin).status_code == 200
    assert client.get("/api/users/me", headers=user_h).status_code == 401  # token lama langsung tak berlaku
