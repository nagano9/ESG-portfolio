"""Alembic: skema dibandingkan dengan app.models; URL dari konfigurasi aplikasi."""
from logging.config import fileConfig

from alembic import context

from app import models  # noqa: F401  (mendaftarkan seluruh tabel)
from app.config import get_settings
from app.database import Base, engine

if context.config.config_file_name:
    fileConfig(context.config.config_file_name)
target_metadata = Base.metadata


def run_offline() -> None:
    context.configure(url=get_settings().database_url, target_metadata=target_metadata, literal_binds=True)
    with context.begin_transaction():
        context.run_migrations()


def run_online() -> None:
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata, compare_type=True)
        with context.begin_transaction():
            context.run_migrations()


run_offline() if context.is_offline_mode() else run_online()
