"""Penyimpanan gambar unggahan dengan pemeriksaan keamanan dasar.

- Jenis file ditentukan dari isi file (magic bytes), bukan dari nama atau Content-Type kiriman klien.
- Hanya JPG, PNG, dan WebP. SVG sengaja ditolak karena bisa memuat script.
- Nama file asli tidak dipakai (cegah path traversal dan tabrakan nama): selalu UUID acak.
- Batas ukuran dibaca sambil mengunggah, jadi file besar tidak dimuat penuh ke memori.
"""
import os
import uuid

from fastapi import HTTPException, UploadFile

from . import config

URL_PREFIX = "/uploads/"


def detect_ext(head: bytes) -> str | None:
    if head.startswith(b"\xff\xd8\xff"):
        return "jpg"
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "png"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "webp"
    return None


def save_image(file: UploadFile) -> str:
    """Simpan gambar dan kembalikan URL relatif, mis. /uploads/ab12....png"""
    max_bytes = config.MAX_UPLOAD_MB * 1024 * 1024
    data = file.file.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise HTTPException(413, f"Ukuran gambar maksimal {config.MAX_UPLOAD_MB} MB")
    if not data:
        raise HTTPException(422, "File kosong")
    ext = detect_ext(data[:16])
    if not ext:
        raise HTTPException(415, "Hanya gambar JPG, PNG, atau WebP yang diterima")
    name = f"{uuid.uuid4().hex}.{ext}"
    os.makedirs(config.UPLOAD_DIR, exist_ok=True)
    with open(os.path.join(config.UPLOAD_DIR, name), "wb") as f:
        f.write(data)
    return URL_PREFIX + name


def delete_file(url: str | None) -> None:
    if not url or not url.startswith(URL_PREFIX):
        return  # bukan file kita (mis. URL luar)
    path = os.path.join(config.UPLOAD_DIR, os.path.basename(url))
    try:
        os.remove(path)
    except FileNotFoundError:
        pass
