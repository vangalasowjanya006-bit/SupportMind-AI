from logging.config import fileConfig

from alembic import context
from sqlalchemy import create_engine, pool

from app import models  # noqa: F401 - register all ORM models
from app.core.config import get_settings
from app.database.session import Base

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = get_settings().resolved_database_url
    if not url:
        raise RuntimeError("DATABASE_URL or POSTGRES_* settings are not configured.")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )
    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    url = get_settings().resolved_database_url
    if not url:
        raise RuntimeError("DATABASE_URL or POSTGRES_* settings are not configured.")
    # Pass the URL directly to create_engine to avoid ConfigParser '%' interpolation errors
    # when passwords contain URL-encoded characters (e.g. %40, %23).
    connectable = create_engine(url, poolclass=pool.NullPool)
    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
