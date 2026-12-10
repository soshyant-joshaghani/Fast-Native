"""Which secrets the API accepts to start with, and what it assumes when not told."""

import pytest
from pydantic import ValidationError

from app.core.config import Settings

STRONG_KEY = "k" * 32


def make_settings(**values):
    """Settings from these values, without reading a .env file."""
    defaults = {
        "POSTGRES_SERVER": "db",
        "POSTGRES_USER": "postgres",
        "FIRST_SUPERUSER": "admin@example.com",
        "FIRST_SUPERUSER_PASSWORD": "a-password-of-my-own",
        "SECRET_KEY": STRONG_KEY,
    }
    return Settings(_env_file=None, **{**defaults, **values})


def test_unset_environment_is_production(monkeypatch):
    monkeypatch.delenv("ENVIRONMENT", raising=False)
    assert make_settings().ENVIRONMENT == "production"


@pytest.mark.parametrize("environment", ["staging", "production"])
@pytest.mark.parametrize(
    "secret_key",
    [
        "changethis",
        "change-me",
        "local-dev-only-replace-with-secrets-token-urlsafe-32",
        "k" * 31,
    ],
)
def test_public_or_short_secret_key_is_refused_outside_local(environment, secret_key):
    with pytest.raises(ValidationError, match="SECRET_KEY"):
        make_settings(ENVIRONMENT=environment, SECRET_KEY=secret_key)


@pytest.mark.parametrize("password", ["changethis", "change-me", "Admin@1234"])
def test_example_superuser_password_is_refused_outside_local(password):
    with pytest.raises(ValidationError, match="FIRST_SUPERUSER_PASSWORD"):
        make_settings(ENVIRONMENT="production", FIRST_SUPERUSER_PASSWORD=password)


def test_local_accepts_the_example_secrets():
    make_settings(
        ENVIRONMENT="local",
        SECRET_KEY="change-me",
        FIRST_SUPERUSER_PASSWORD="Admin@1234",
    )


def test_refusal_does_not_print_the_secrets():
    with pytest.raises(ValidationError) as refused:
        make_settings(ENVIRONMENT="production", FIRST_SUPERUSER_PASSWORD="Admin@1234")
    assert STRONG_KEY not in str(refused.value)
    assert "Admin@1234" not in str(refused.value)


@pytest.mark.parametrize(
    ("environment", "expose", "served"),
    [
        ("local", False, True),
        ("staging", False, False),
        ("production", False, False),
        ("production", True, True),
    ],
)
def test_api_docs_are_for_local_unless_exposed(environment, expose, served):
    settings = make_settings(ENVIRONMENT=environment, EXPOSE_API_DOCS=expose)
    assert settings.api_docs_enabled is served
