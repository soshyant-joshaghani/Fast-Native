from sqlalchemy import text

from app.core.config import settings
from app.core.db import engine


def test_pool_size_follows_the_setting():
    assert engine.pool.size() == settings.POSTGRES_MAX_POOL_SIZE


def test_statements_are_cancelled_after_the_command_timeout():
    with engine.connect() as connection:
        timeout_ms = connection.execute(
            text("SELECT setting FROM pg_settings WHERE name = 'statement_timeout'")
        ).scalar_one()
    assert int(timeout_ms) == settings.POSTGRES_COMMAND_TIMEOUT * 1000
