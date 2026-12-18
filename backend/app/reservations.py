"""Logika reservasi meja berbasis slot waktu.

Aturan:
- Slot tiap 30 menit di dalam jam buka; slot terakhir 60 menit sebelum tutup (maks. sebelum 24:00).
- Setiap reservasi menahan satu meja selama 120 menit.
- Kapasitas = jumlah_meja. Reservasi pending dan confirmed sama-sama menahan meja;
  rejected/cancelled melepaskannya.
- Bisa dipesan 30 menit ke depan sampai 30 hari ke depan (waktu WIB).
"""
import threading
from datetime import date, datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .models import Reservation, ResStatus, Warkop
from .services import _minutes, now_wib

STEP = 30
DURASI = 120
LEAD_MIN = 30
HORIZON_HARI = 30
MAKS_AKTIF_PER_USER = 5
AKTIF = (ResStatus.pending, ResStatus.confirmed)

# Mencegah dua permintaan bersamaan sama-sama lolos cek kapasitas (untuk satu proses server).
# Untuk banyak proses/server, pakai transaksi SERIALIZABLE atau row lock di PostgreSQL.
_lock = threading.Lock()


def _hhmm(m: int) -> str:
    return f"{m // 60:02d}:{m % 60:02d}"


def _window(w: Warkop) -> tuple[int, int]:
    """Jendela slot (menit sejak 00:00) untuk tanggal mulai: [awal, akhir]."""
    if w.buka_24_jam:
        return 0, 24 * 60 - STEP
    o, c = _minutes(w.jam_buka), _minutes(w.jam_tutup)
    if o == c:
        return 1, 0  # kosong
    if c < o:
        c += 24 * 60  # lewat tengah malam
    last = min(c - 60, 24 * 60 - STEP)
    first = -(-o // STEP) * STEP  # bulatkan ke atas ke kelipatan 30
    return first, last


def _load(db: Session, warkop_id: int, tanggal: date) -> list[tuple[int, int]]:
    rows = db.execute(
        select(Reservation.jam, Reservation.jumlah_orang).where(
            Reservation.warkop_id == warkop_id, Reservation.tanggal == tanggal,
            Reservation.status.in_(AKTIF),
        )
    ).all()
    return [(_minutes(j), n) for j, n in rows]


def _terpakai(booked: list[tuple[int, int]], start: int) -> int:
    """Jumlah meja terpakai terbesar sepanjang [start, start+DURASI)."""
    worst = 0
    for t in range(start, start + DURASI, STEP):
        n = sum(1 for b, _ in booked if b <= t < b + DURASI)
        worst = max(worst, n)
    return worst


def _cek_tanggal(tanggal: date, now: datetime) -> None:
    if tanggal < now.date():
        raise HTTPException(422, "Tanggal sudah lewat")
    if tanggal > now.date() + timedelta(days=HORIZON_HARI):
        raise HTTPException(422, f"Reservasi maksimal {HORIZON_HARI} hari ke depan")


def daftar_slot(db: Session, w: Warkop, tanggal: date, now: datetime | None = None) -> list[dict]:
    now = now or now_wib()
    _cek_tanggal(tanggal, now)
    if not (w.terima_reservasi and w.jumlah_meja > 0):
        return []
    first, last = _window(w)
    booked = _load(db, w.id, tanggal)
    batas = now.hour * 60 + now.minute + LEAD_MIN if tanggal == now.date() else -1
    out = []
    for m in range(first, last + 1, STEP):
        sisa = w.jumlah_meja - _terpakai(booked, m)
        out.append({"jam": _hhmm(m), "sisa": max(sisa, 0), "tersedia": sisa > 0 and m >= batas})
    return out


def buat(db: Session, w: Warkop, user_id: int, tanggal: date, jam: str, orang: int, catatan: str,
         now: datetime | None = None) -> Reservation:
    now = now or now_wib()
    if not (w.terima_reservasi and w.jumlah_meja > 0):
        raise HTTPException(409, "Tempat ini belum menerima reservasi")
    _cek_tanggal(tanggal, now)
    m = _minutes(jam)
    first, last = _window(w)
    if m % STEP or not (first <= m <= last):
        raise HTTPException(422, "Jam di luar slot yang tersedia")
    if tanggal == now.date() and m < now.hour * 60 + now.minute + LEAD_MIN:
        raise HTTPException(422, f"Reservasi minimal {LEAD_MIN} menit dari sekarang")

    with _lock:
        aktif = db.scalar(
            select(func.count()).select_from(Reservation).where(
                Reservation.user_id == user_id, Reservation.status.in_(AKTIF),
                Reservation.tanggal >= now.date(),
            )
        ) or 0
        if aktif >= MAKS_AKTIF_PER_USER:
            raise HTTPException(429, f"Maksimal {MAKS_AKTIF_PER_USER} reservasi aktif sekaligus")
        dup = db.scalar(
            select(Reservation.id).where(
                Reservation.user_id == user_id, Reservation.warkop_id == w.id,
                Reservation.tanggal == tanggal, Reservation.jam == jam, Reservation.status.in_(AKTIF),
            )
        )
        if dup:
            raise HTTPException(409, "Anda sudah punya reservasi di jam ini")
        if _terpakai(_load(db, w.id, tanggal), m) >= w.jumlah_meja:
            raise HTTPException(409, "Slot ini sudah penuh, pilih jam lain")
        r = Reservation(warkop_id=w.id, user_id=user_id, tanggal=tanggal, jam=jam,
                        jumlah_orang=orang, catatan=catatan.strip())
        db.add(r)
        db.commit()
        db.refresh(r)
    return r


def serialize_res(r: Reservation) -> dict:
    return {
        "id": r.id, "warkop_id": r.warkop_id, "warkop_nama": r.warkop.nama, "user_nama": r.user.name,
        "tanggal": r.tanggal, "jam": r.jam, "jumlah_orang": r.jumlah_orang, "catatan": r.catatan,
        "status": r.status.value, "created_at": r.created_at,
    }
