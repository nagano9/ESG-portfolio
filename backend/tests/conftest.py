"""Lingkungan uji: SQLite in-memory, skema via create_all, maker-checker nonaktif secara
bawaan (diaktifkan per uji lewat fixture `approval`). Harus diset sebelum app diimpor."""
import os

os.environ["DATABASE_URL"] = "sqlite://"
os.environ["SEED_ON_STARTUP"] = "true"
os.environ["AUTO_CREATE_SCHEMA"] = "true"
os.environ["APPROVAL_REQUIRED"] = "false"
