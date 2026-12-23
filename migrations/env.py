"""Run migrations with the same connection settings as FastAPI."""

from alembic import context

import database
from models import Base


if context.is_offline_mode():
    context.configure(
        url=database.engine.url, target_metadata=Base.metadata, literal_binds=True
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    with database.engine.connect() as connection:
        context.configure(connection=connection, target_metadata=Base.metadata)
        with context.begin_transaction():
            context.run_migrations()
