
from logging.config import fileConfig

from alembic import context

from database import Base, engine
import models


config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)


# Метаданные моделей для автоматического создания миграций
target_metadata = Base.metadata


def run_migrations_offline() -> None:
    url = engine.url.render_as_string(hide_password=False)

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        render_as_batch=True
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    with engine.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            render_as_batch=True
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
