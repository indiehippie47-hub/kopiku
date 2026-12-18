"""Data awal: fasilitas, akun admin, dan 10 warkop/cafe di Banda Aceh & Aceh Besar.

Jalankan manual:   python -m app.seed [--demo-reviews]

CATATAN DATA
- Nama, kawasan, dan (untuk Solong, Cut Zein, SAHO) alamat diambil dari sumber publik.
- Koordinat bersifat PERKIRAAN, sedangkan fasilitas, rentang harga, dan jam buka (di luar yang
  disebut sumber) adalah NILAI CONTOH. Semua entri ditandai data_terverifikasi=False.
  Verifikasi langsung di lokasi / Google Maps, lalu perbarui lewat dashboard merchant/admin.
- Tiga entri bertanda "(contoh)" hanyalah placeholder untuk melengkapi 10 data.
"""
import random
import sys

from sqlalchemy import select
from sqlalchemy.orm import Session

from . import config
from .database import Base, SessionLocal, engine
from .migrate import ensure_columns
from .models import (
    Facility, Review, Role, User, VerifStatus, Warkop,
)
from .security import hash_password
from .services import recompute_rating

# System user untuk impor otomatis OSM
SYSTEM_USER_EMAIL = "system@kopiku.local"
SYSTEM_USER_NAME = "KopiKu System"

FACILITIES = [
    ("wifi", "Wi-Fi"),
    ("colokan", "Colokan Listrik"),
    ("ac", "AC"),
    ("parkir", "Parkir"),
    ("mushola", "Mushola"),
    ("outdoor", "Outdoor"),
]

# (nama, kota, area, alamat, lat, lng, buka, tutup, 24jam, hmin, hmax, tag, fasilitas, deskripsi, telepon)
WARKOP = [
    ("Warkop Solong Ulee Kareng", "Banda Aceh", "Ulee Kareng",
     "Jl. T. Iskandar Muda No. 13-14, Ulee Kareng", 5.5463, 95.3498, "06:00", "23:00", False, 8000, 25000,
     "KOPI LEGENDARIS", ["wifi", "parkir", "mushola", "outdoor"],
     "Warkop legendaris di pasar Ulee Kareng yang berdiri sejak 1974. Terkenal dengan kopi saring dan sanger "
     "yang diseduh dengan cara tradisional.", None),
    ("Warkop Cut Zein", "Banda Aceh", "Ulee Kareng",
     "Jl. T. Iskandar No. 25-27, Lambhuk, Ulee Kareng", 5.5485, 95.3460, "05:00", "18:00", False, 7000, 20000,
     "SARAPAN & KOPI", ["parkir", "outdoor"],
     "Warkop klasik di koridor kopi Ulee Kareng, ramai sejak pagi untuk sarapan dan kopi saring.", None),
    ("Warkop Cut Nun", "Banda Aceh", "Ulee Kareng",
     "Kawasan Ulee Kareng, Banda Aceh", 5.5440, 95.3535, "06:00", "23:00", False, 7000, 22000,
     "KOPI TRADISIONAL", ["parkir", "outdoor", "mushola"],
     "Salah satu kedai kopi legendaris Ulee Kareng, tempat berkumpul dan berdiskusi warga sambil menyeruput kopi.",
     None),
    ("Zakir Kupi", "Banda Aceh", "Lamprit",
     "Lamprit, Banda Aceh", 5.5565, 95.3330, "07:00", "00:00", False, 10000, 25000,
     "ROBUSTA SARING", ["wifi", "colokan", "parkir"],
     "Warkop bergaya tradisional di Lamprit yang fokus pada robusta saring, tanpa arabika. Sanger-nya jadi andalan.",
     None),
    ("Morning Mama", "Banda Aceh", "Banda Aceh",
     "Banda Aceh (lokasi tepat belum diverifikasi)", 5.5560, 95.3230, "08:00", "22:00", False, 15000, 40000,
     "RUANG UNTUK PEREMPUAN", ["wifi", "colokan", "ac"],
     "Kafe yang dikelola perempuan, menghadirkan ruang nyaman di kota yang warkopnya lama didominasi laki-laki.",
     None),
    ("3in1 Coffee", "Banda Aceh", "Banda Aceh",
     "Banda Aceh (lokasi tepat belum diverifikasi)", 5.5600, 95.3300, "09:00", "02:00", False, 12000, 35000,
     "NONGKRONG ANAK MUDA", ["wifi", "colokan", "ac", "parkir"],
     "Kafe luas yang populer di kalangan anak muda Banda Aceh untuk nongkrong dan mengerjakan tugas.", None),
    ("SAHO Coffee and Roastery", "Aceh Besar", "Lhoknga",
     "Jl. Pantai Babah Kuala, Mon Ikeun, Lhoknga", 5.4670, 95.2390, "09:00", "22:00", False, 15000, 45000,
     "ROASTERY DI PANTAI", ["wifi", "parkir", "outdoor", "mushola"],
     "Kedai kopi dan roastery dekat pantai di Lhoknga, Aceh Besar. Tempat duduk outdoor dan cocok untuk "
     "bersantai sehabis menyusuri pantai barat.", "+62 811-6892-018"),
    ("Warkop Lampuuk (contoh)", "Aceh Besar", "Lhoknga",
     "Kawasan Pantai Lampuuk, Lhoknga", 5.4835, 95.2400, "08:00", "21:00", False, 8000, 25000,
     "DEKAT PANTAI", ["parkir", "outdoor", "mushola"],
     "Data contoh: placeholder warkop pantai di Aceh Besar. Ganti dengan data asli.", None),
    ("Kopi Indrapuri (contoh)", "Aceh Besar", "Indrapuri",
     "Kawasan Indrapuri, Aceh Besar", 5.4650, 95.4490, "07:00", "22:00", False, 7000, 20000,
     "WARKOP KAMPUNG", ["wifi", "parkir", "mushola"],
     "Data contoh: placeholder warkop di Aceh Besar. Ganti dengan data asli.", None),
    ("Warkop Lamnyong (contoh)", "Banda Aceh", "Syiah Kuala",
     "Kawasan Lamnyong, Syiah Kuala", 5.5700, 95.3680, "00:00", "00:00", True, 6000, 18000,
     "BUKA 24 JAM", ["wifi", "colokan", "parkir", "outdoor"],
     "Data contoh: placeholder warkop 24 jam dekat kampus. Ganti dengan data asli.", None),
]

MEJA_CONTOH = {
    "Warkop Solong Ulee Kareng": 8,
    "Warkop Cut Nun": 6,
    "Zakir Kupi": 6,
    "Morning Mama": 5,
    "3in1 Coffee": 10,
    "SAHO Coffee and Roastery": 8,
}

DEMO_COMMENTS = {
    5: ["Kopinya mantap, suasananya enak banget.", "Tempatnya nyaman, wifi lancar, betah lama-lama.",
        "Recommended! Sanger-nya pas."],
    4: ["Enak, cuma kadang agak ramai.", "Kopinya bagus, parkiran lumayan penuh waktu sore."],
    3: ["Lumayan, harga sesuai.", "Biasa saja tapi tempatnya bersih."],
}


def seed(db: Session, demo_reviews: bool = False) -> None:
    for slug, nama in FACILITIES:
        if not db.scalar(select(Facility.id).where(Facility.slug == slug)):
            db.add(Facility(slug=slug, nama=nama))
    db.flush()

    if not db.scalar(select(User.id).where(User.email == config.ADMIN_EMAIL)):
        db.add(User(name="Admin KopiKu", email=config.ADMIN_EMAIL,
                    password_hash=hash_password(config.ADMIN_PASSWORD), role=Role.super_admin))
    else:
        # Ensure existing admin is promoted to super_admin
        admin_user = db.scalar(select(User).where(User.email == config.ADMIN_EMAIL))
        if admin_user and admin_user.role != Role.super_admin:
            admin_user.role = Role.super_admin

    # System user untuk impor otomatis OSM (tidak bisa login)
    if not db.scalar(select(User.id).where(User.email == SYSTEM_USER_EMAIL)):
        db.add(User(
            name=SYSTEM_USER_NAME,
            email=SYSTEM_USER_EMAIL,
            password_hash=hash_password("system-no-login-" + config.SECRET_KEY[:32]),
            role=Role.user,
            is_active=False  # System user tidak bisa login
        ))

    if not db.scalar(select(Warkop.id).limit(1)):
        fac = {f.slug: f for f in db.scalars(select(Facility)).all()}
        for (nama, kota, area, alamat, lat, lng, buka, tutup, h24, hmin, hmax, tag, fasil, desk, tel) in WARKOP:
            w = Warkop(
                nama=nama, kota=kota, area=area, alamat=alamat, latitude=lat, longitude=lng,
                jam_buka=buka, jam_tutup=tutup, buka_24_jam=h24, harga_min=hmin, harga_max=hmax,
                tag=tag, deskripsi=desk, telepon=tel, status_verifikasi=VerifStatus.approved,
                data_terverifikasi=False,
            )
            w.fasilitas = [fac[s] for s in fasil]
            db.add(w)
    db.flush()

    # Reservasi meja diaktifkan untuk tempat bawaan yang belum punya pemilik dan belum diatur.
    # Jumlah meja hanyalah nilai CONTOH; pemilik/admin bisa mengubahnya di /kelola.
    for w in db.scalars(
        select(Warkop).where(Warkop.owner_id.is_(None), Warkop.jumlah_meja == 0,
                             Warkop.terima_reservasi.is_(False))
    ).all():
        if w.nama in MEJA_CONTOH:
            w.jumlah_meja, w.terima_reservasi = MEJA_CONTOH[w.nama], True
    db.flush()

    if demo_reviews and not db.scalar(select(Review.id).limit(1)):
        rng = random.Random(42)
        users = []
        for i in range(1, 7):
            email = f"demo{i}@kopiku.local"
            u = db.scalar(select(User).where(User.email == email))
            if not u:
                u = User(name=f"Pengguna Demo {i}", email=email,
                         password_hash=hash_password("demo-password-123"))
                db.add(u)
            users.append(u)
        db.flush()
        for w in db.scalars(select(Warkop)).all():
            for u in rng.sample(users, k=rng.randint(2, 5)):
                stars = rng.choice([5, 5, 5, 4, 4, 3])
                db.add(Review(warkop_id=w.id, user_id=u.id, rating=stars,
                              komentar="[Demo] " + rng.choice(DEMO_COMMENTS[stars])))
        db.flush()
        for w in db.scalars(select(Warkop)).all():
            recompute_rating(db, w.id)
    db.commit()


def main() -> None:
    Base.metadata.create_all(engine)
    ensure_columns(engine)
    with SessionLocal() as db:
        seed(db, demo_reviews="--demo-reviews" in sys.argv)
    print("Seed selesai.")


if __name__ == "__main__":
    main()
