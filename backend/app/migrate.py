"""Migrasi ringan: menambah kolom/indeks baru ke tabel lama tanpa menghapus data.

`Base.metadata.create_all` hanya membuat tabel yang belum ada, bukan menambah kolom.
Untuk proyek yang lebih besar, ganti dengan Alembic (lihat SRS bagian 6.3).
"""
from sqlalchemy import inspect, text
from sqlalchemy.engine import Engine

# (tabel, kolom, definisi). Nama ditulis tetap di sini, tidak berasal dari input pengguna.
NEW_COLUMNS = [
    ("warkop", "terima_reservasi", "BOOLEAN NOT NULL DEFAULT FALSE"),
    ("warkop", "jumlah_meja", "INTEGER NOT NULL DEFAULT 0"),
    ("warkop", "website", "VARCHAR(500)"),
    ("warkop", "sumber", "VARCHAR(20) NOT NULL DEFAULT 'manual'"),
    ("warkop", "osm_type", "VARCHAR(20)"),
    ("warkop", "osm_id", "BIGINT"),
]

# (nama indeks, tabel, kolom, opsi) — dibuat setelah kolom tersedia.
NEW_INDEXES = [
    ("ix_warkop_osm", "warkop", "osm_type, osm_id", "UNIQUE"),
]


def ensure_columns(engine: Engine) -> None:
    insp = inspect(engine)
    have: dict[str, set[str]] = {}
    for table, _, _ in NEW_COLUMNS:
        if table not in have and insp.has_table(table):
            have[table] = {c["name"] for c in insp.get_columns(table)}
    with engine.begin() as conn:
        for table, column, ddl in NEW_COLUMNS:
            if table in have and column not in have[table]:
                conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {column} {ddl}"))
        for name, table, columns, options in NEW_INDEXES:
            if table in have:
                # `options` hanya "UNIQUE" atau kosong; keduanya konstanta di atas.
                conn.execute(
                    text(f"CREATE {options + ' ' if options else ''}INDEX IF NOT EXISTS {name} ON {table} ({columns})")
                )
