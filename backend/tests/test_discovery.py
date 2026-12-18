"""Tes penemuan OpenStreetMap, deteksi duplikat, impor, dan cache Overpass."""
import pytest

from app import config, osm
from app.osm import BBox, OsmError
from tests.test_api import admin_headers, client, register  # noqa: F401

CAND = {
    "osm_type": "node",
    "osm_id": 900001,
    "nama": "Kafe Uji OSM",
    "latitude": 5.6010,
    "longitude": 95.4010,
    "alamat": "Jl. Uji OSM No. 7, Banda Aceh",
    "kota": "Banda Aceh",
    "area": "Ulee Kareng",
    "opening_hours": "Mo-Su 09:00-23:00",
    "jam_buka": "09:00",
    "jam_tutup": "23:00",
    "buka_24_jam": False,
    "website": "kafeuji.example.com",
    "telepon": "+62 812-3456-7890",
    "cuisine": "coffee_shop",
}

# Nama & koordinat sama dengan data seed -> harus terdeteksi duplikat.
SEED_DUP = {
    **CAND,
    "osm_id": 900002,
    "nama": "Warkop Solong Ulee Kareng",
    "latitude": 5.5463,
    "longitude": 95.3498,
}


def fake_fetch(items, cached=False):
    def _fetch(_bbox):
        return [dict(x) for x in items], cached

    return _fetch


def test_discovery_marks_existing_shop(client, monkeypatch):
    monkeypatch.setattr("app.routers.discovery.fetch_cafes", fake_fetch([CAND, SEED_DUP]))
    r = client.get(
        "/api/discovery/nearby",
        params={"south": 5.54, "west": 95.34, "north": 5.55, "east": 95.36},
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data["total"] == 2 and data["cached"] is False
    items = {i["nama"]: i for i in data["items"]}
    assert items["Kafe Uji OSM"]["sudah_ada"] is False
    assert items["Warkop Solong Ulee Kareng"]["sudah_ada"] is True
    assert items["Warkop Solong Ulee Kareng"]["warkop_id"]


def test_discovery_rejects_bad_bbox(client, monkeypatch):
    monkeypatch.setattr("app.routers.discovery.fetch_cafes", fake_fetch([CAND]))
    assert client.get(
        "/api/discovery/nearby",
        params={"south": 5.6, "west": 95.3, "north": 5.5, "east": 95.4},
    ).status_code == 422
    # Area terlalu luas (sekitar 2 derajat x 2 derajat).
    assert client.get(
        "/api/discovery/nearby",
        params={"south": 4.0, "west": 94.0, "north": 6.0, "east": 96.0},
    ).status_code == 422


def test_discovery_upstream_error(client, monkeypatch):
    def boom(_bbox):
        raise OsmError("Overpass sedang sibuk")

    monkeypatch.setattr("app.routers.discovery.fetch_cafes", boom)
    r = client.get(
        "/api/discovery/nearby",
        params={"south": 5.54, "west": 95.34, "north": 5.55, "east": 95.36},
    )
    assert r.status_code == 502 and "sibuk" in r.json()["detail"]


def test_import_requires_login(client):
    assert client.post("/api/discovery/import", json=CAND).status_code == 401


def test_user_import_is_pending_then_approved(client):
    headers = register(client, "disc@example.com")
    r = client.post("/api/discovery/import", json=CAND, headers=headers)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["created"] is True and body["duplicate"] is False
    wid = body["warkop"]["id"]
    assert body["warkop"]["status_verifikasi"] == "approved"
    assert body["warkop"]["sumber"] == "osm"
    assert body["warkop"]["osm_id"] == CAND["osm_id"]
    assert body["warkop"]["website"] == "https://kafeuji.example.com"
    assert body["warkop"]["jam_buka"] == "09:00"
    # Baru ditambahkan, langsung tampil publik (bukan pending).
    assert client.get(f"/api/warkop/{wid}").status_code == 200


def test_admin_import_is_approved(client):
    r = client.post(
        "/api/discovery/import",
        json={**CAND, "osm_id": 900010, "nama": "Kafe Admin OSM"},
        headers=admin_headers(client),
    )
    assert r.status_code == 200, r.text
    assert r.json()["warkop"]["status_verifikasi"] == "approved"
    assert client.get(f"/api/warkop/{r.json()['warkop']['id']}").status_code == 200


def test_import_detects_seed_duplicate(client):
    r = client.post("/api/discovery/import", json=SEED_DUP, headers=register(client))
    assert r.status_code == 200
    assert r.json()["duplicate"] is True
    assert r.json()["warkop"]["nama"] == "Warkop Solong Ulee Kareng"


def test_overpass_cache_and_parsing(monkeypatch):
    osm._cache.clear()
    monkeypatch.setattr(config, "OVERPASS_MIN_INTERVAL_SECONDS", 0)
    calls = []

    class Resp:
        status_code = 200
        headers = {"content-type": "application/json"}

        def json(self):
            return {
                "elements": [
                    {
                        "type": "node",
                        "id": 12345,
                        "lat": -5.55,
                        "lon": 95.32,
                        "tags": {
                            "amenity": "cafe",
                            "name": "Kopi Cache",
                            "opening_hours": "24/7",
                            "website": "https://contoh.test",
                            "addr:street": "Jl. Cache",
                            "addr:city": "Banda Aceh",
                        },
                    },
                    # way tanpa center -> dilewati, bukan crash
                    {"type": "way", "id": 55, "tags": {"amenity": "cafe", "name": "Tanpa Titik"}},
                ]
            }

    def post(*_args, **_kwargs):
        calls.append(1)
        return Resp()

    monkeypatch.setattr(osm.httpx, "post", post)
    bbox = BBox(south=-5.56, west=95.31, north=-5.54, east=95.33)
    items, cached = osm.fetch_cafes(bbox)
    assert cached is False and len(items) == 1
    got = items[0]
    assert got["nama"] == "Kopi Cache"
    assert got["buka_24_jam"] is True and got["jam_buka"] == "00:00"
    assert got["kota"] == "Banda Aceh" and got["alamat"].startswith("Jl. Cache")
    again, cached = osm.fetch_cafes(bbox)
    assert cached is True and again[0]["osm_id"] == 12345 and len(calls) == 1


def test_overpass_falls_back_to_mirror(monkeypatch):
    osm._cache.clear()
    monkeypatch.setattr(config, "OVERPASS_MIN_INTERVAL_SECONDS", 0)
    # Jangan bergantung pada backend/.env (mis. mirror kumi) agar tes hermetis.
    monkeypatch.setattr(config, "OVERPASS_URL", "https://overpass-api.de/api/interpreter")
    monkeypatch.setattr(config, "OVERPASS_FALLBACK_URLS", ["https://mirror.test/api/interpreter"])
    calls = []

    class Busy:
        status_code = 502
        headers = {"content-type": "text/html"}
        text = "server busy"

        def json(self):
            raise ValueError

    class Ok:
        status_code = 200
        headers = {"content-type": "application/json"}

        def json(self):
            return {
                "elements": [
                    {
                        "type": "node",
                        "id": 77,
                        "lat": 5.55,
                        "lon": 95.32,
                        "tags": {"amenity": "cafe", "name": "Kopi Mirror"},
                    }
                ]
            }

    def post(url, *_args, **_kwargs):
        calls.append(url)
        return Busy() if "overpass-api.de" in url else Ok()

    monkeypatch.setattr(osm.httpx, "post", post)
    items, cached = osm.fetch_cafes(BBox(south=5.54, west=95.31, north=5.56, east=95.35))
    assert cached is False and [x["nama"] for x in items] == ["Kopi Mirror"]
    assert len(calls) == 2 and "mirror.test" in calls[1]


def test_parse_opening_hours():
    assert osm.parse_opening_hours("24/7") == ("00:00", "00:00", True)
    assert osm.parse_opening_hours("Mo-Fr 09:00-22:00; Sa 10:00-23:00") == ("09:00", "22:00", False)
    assert osm.parse_opening_hours("8:00-17:30") == ("08:00", "17:30", False)
    assert osm.parse_opening_hours(None) == ("08:00", "22:00", False)
