from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool

from app.core.config import settings
from app.models.base import Base

# Import de tous les models pour qu'ils soient enregistrés dans Base.metadata
# Sans ces imports, Alembic ne détecte pas les tables à créer
import app.models.user_model  # noqa: F401
import app.models.user_trading_config_model  # noqa: F401
import app.models.paper_position_model  # noqa: F401
import app.models.user_reset_log_model  # noqa: F401
import app.models.user_event_model  # noqa: F401

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# On injecte la DATABASE_URL depuis Pydantic Settings — pas depuis alembic.ini
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)

target_metadata = Base.metadata


def run_migrations_offline() -> None:
    """
    Exécute les migrations sans connexion active à la DB.
    Génère le SQL brut dans stdout.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Exécute les migrations avec une connexion active à la DB.
    Mode standard pour les déploiements.
    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
