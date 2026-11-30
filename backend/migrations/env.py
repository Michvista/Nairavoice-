from alembic import context

from nairavoice import models  # noqa: F401  registers app tables
from nairavoice.bank import (
    flutterwave_models,  # noqa: F401  registers payment provider tables
    sandbox_models,  # noqa: F401  registers sandbox tables
)
from nairavoice.config import get_settings
from nairavoice.db import Base, make_engine

target_metadata = Base.metadata


def run_offline() -> None:
    context.configure(
        url=get_settings().database_url, target_metadata=target_metadata, literal_binds=True
    )
    with context.begin_transaction():
        context.run_migrations()


def run_online() -> None:
    engine = make_engine(get_settings().database_url)
    with engine.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_offline()
else:
    run_online()
