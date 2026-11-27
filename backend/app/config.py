"""Konfigurasi aplikasi — seluruh nilai dibaca dari environment variable."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    app_name: str = "PLN NR Green Portfolio"
    # "production": aplikasi menolak berjalan dengan SECRET_KEY bawaan atau terlalu pendek
    environment: str = "development"
    # Notifikasi email (opsional). Kosongkan SMTP_HOST untuk menonaktifkan.
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = "green-portfolio@localhost"
    smtp_starttls: bool = True
    app_url: str = "http://localhost:3000"
    database_url: str = "postgresql+psycopg://plnnr:plnnr_dev@localhost:5432/plnnr"
    secret_key: str = "ganti-dengan-secret-acak-minimal-32-karakter"
    access_token_expire_minutes: int = 480
    cors_origins: str = "http://localhost:3000"
    seed_on_startup: bool = True
    # False = hanya akun awal dan asumsi scope, tanpa proyek/produksi/faktor emisi contoh
    seed_demo_data: bool = True
    # Kata sandi awal untuk akun contoh hasil seed. Wajib diganti di produksi.
    seed_user_password: str = "PlnNR#2026"
    # Faktor emisi cadangan (tCO2/MWh) bila tidak ada faktor yang cocok di tabel.
    fallback_emission_factor: float = 0.0
    # Maker-checker: perubahan faktor emisi, asumsi scope, produksi, dan penghapusan proyek
    # harus disetujui pengguna lain yang berwenang sebelum berlaku.
    approval_required: bool = True
    # Skema dikelola Alembic. True hanya untuk uji/dev cepat (create_all tanpa migrasi).
    auto_create_schema: bool = False
    # Peran yang boleh MELIHAT data investor (ekuitas, dividen, DSCR). Tambahkan "viewer" bila
    # manajemen memakai peran Viewer dan perlu melihatnya.
    investor_view_roles: str = "admin,portfolio_manager"
    login_max_failures: int = 5
    login_lockout_minutes: int = 15

    def assert_safe(self) -> None:
        """Dipanggil saat startup; mencegah deployment dengan kunci JWT yang dapat ditebak."""
        if self.environment.lower() == "production" and (
            len(self.secret_key) < 32 or self.secret_key.startswith("ganti-")
        ):
            raise RuntimeError("SECRET_KEY bawaan atau terlalu pendek. Isi SECRET_KEY acak minimal 32 karakter.")
        if self.environment.lower() == "production" and self.seed_on_startup and (
            self.seed_user_password == "PlnNR#2026" or self.seed_user_password.startswith("ganti-")
        ):
            raise RuntimeError("SEED_USER_PASSWORD masih nilai contoh. Ganti, atau set SEED_ON_STARTUP=false.")

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
