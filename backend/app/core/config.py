from pathlib import Path
from typing import Annotated, Any, Literal
from urllib.parse import quote

from pydantic import (
    AnyUrl,
    BeforeValidator,
    EmailStr,
    Field,
    HttpUrl,
    PostgresDsn,
    computed_field,
    model_validator,
)
from pydantic_settings import BaseSettings, SettingsConfigDict
from typing_extensions import Self


def parse_cors(v: Any) -> list[str] | str:
    if isinstance(v, str) and not v.startswith("["):
        return [i.strip() for i in v.split(",") if i.strip()]
    if isinstance(v, list | str):
        return v
    raise ValueError(v)


# backend/app/core/config.py → fast-svelte/.env
_ENV_FILE = str(Path(__file__).resolve().parents[3] / ".env")

# Secrets that ship in this repository, so everyone who has read it knows them.
_PLACEHOLDER_SECRETS = {
    "changethis",
    "change-me",
    "local-dev-only-replace-with-secrets-token-urlsafe-32",
}
_PLACEHOLDER_PASSWORDS = {"changethis", "change-me", "Admin@1234"}
_SECRET_KEY_MIN_LENGTH = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=_ENV_FILE,
        env_ignore_empty=True,
        extra="ignore",
        # A refused start must not print the secrets it was given into the log.
        hide_input_in_errors=True,
    )

    API_V1_STR: str = "/api/v1"
    SECRET_KEY: str = "changethis"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 8
    FRONTEND_HOST: str = "http://dashboard.localhost"
    # Unset means production: a server that forgot to say where it runs gets the strict rules.
    ENVIRONMENT: Literal["local", "staging", "production"] = "production"
    # Publish /docs, /sdoc and the OpenAPI document outside local.
    EXPOSE_API_DOCS: bool = False

    BACKEND_CORS_ORIGINS: Annotated[
        list[AnyUrl] | str, BeforeValidator(parse_cors)
    ] = []

    @computed_field  # type: ignore[prop-decorator]
    @property
    def all_cors_origins(self) -> list[str]:
        return [str(origin).rstrip("/") for origin in self.BACKEND_CORS_ORIGINS] + [
            self.FRONTEND_HOST
        ]

    PROJECT_NAME: str = "fast-svelte"
    SENTRY_DSN: HttpUrl | None = None

    POSTGRES_SERVER: str
    POSTGRES_PORT: int = 5432
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str = ""
    POSTGRES_DB: str = ""
    POSTGRES_MAX_POOL_SIZE: int = Field(default=20, ge=1)
    # Seconds before PostgreSQL cancels a statement. 0 means never.
    POSTGRES_COMMAND_TIMEOUT: int = Field(default=60, ge=0)

    REDIS_HOST: str = "localhost"
    REDIS_PORT: int = 6379
    REDIS_DB: int = 0
    REDIS_PASSWORD: str = ""

    FIRST_SUPERUSER: EmailStr
    FIRST_SUPERUSER_PASSWORD: str
    EMAIL_TEST_USER: EmailStr = "test@example.com"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def REDIS_URL(self) -> str:
        if self.REDIS_PASSWORD:
            enc = quote(self.REDIS_PASSWORD, safe="")
            auth_part = f":{enc}@"
        else:
            auth_part = ""
        return f"redis://{auth_part}{self.REDIS_HOST}:{self.REDIS_PORT}/{self.REDIS_DB}"

    @computed_field  # type: ignore[prop-decorator]
    @property
    def CORE_SQLALCHEMY_DATABASE_URI(self) -> PostgresDsn:
        return PostgresDsn.build(
            scheme="postgresql+psycopg",
            username=self.POSTGRES_USER,
            password=self.POSTGRES_PASSWORD,
            host=self.POSTGRES_SERVER,
            port=self.POSTGRES_PORT,
            path=self.POSTGRES_DB,
        )

    @property
    def api_docs_enabled(self) -> bool:
        return self.ENVIRONMENT == "local" or self.EXPOSE_API_DOCS

    @model_validator(mode="after")
    def _refuse_public_secrets(self) -> Self:
        """Outside local, refuse a secret that ships in this repository or is guessable."""
        if self.ENVIRONMENT == "local":
            return self
        if (
            self.SECRET_KEY in _PLACEHOLDER_SECRETS
            or len(self.SECRET_KEY) < _SECRET_KEY_MIN_LENGTH
        ):
            raise ValueError(
                "SECRET_KEY must be set to your own random value of at least "
                f"{_SECRET_KEY_MIN_LENGTH} characters when ENVIRONMENT is {self.ENVIRONMENT}"
            )
        if self.FIRST_SUPERUSER_PASSWORD in _PLACEHOLDER_PASSWORDS:
            raise ValueError(
                "FIRST_SUPERUSER_PASSWORD must be changed from the example "
                f"when ENVIRONMENT is {self.ENVIRONMENT}"
            )
        return self


settings = Settings()  # type: ignore
