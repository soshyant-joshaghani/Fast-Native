from sqlmodel import Session, create_engine, select

from app.core.config import settings
from app.modules.base.users import crud
from app.modules.base.users.models import User, UserCreate

# A query that never ends would keep its connection until the pool has none left.
_connect_args = (
    {"options": f"-c statement_timeout={settings.POSTGRES_COMMAND_TIMEOUT}s"}
    if settings.POSTGRES_COMMAND_TIMEOUT
    else {}
)

engine = create_engine(
    str(settings.CORE_SQLALCHEMY_DATABASE_URI),
    pool_size=settings.POSTGRES_MAX_POOL_SIZE,
    max_overflow=0,
    pool_pre_ping=True,
    pool_recycle=1800,
    connect_args=_connect_args,
)


def init_db(session: Session) -> None:
    user = session.exec(
        select(User).where(User.email == settings.FIRST_SUPERUSER)
    ).first()
    if not user:
        user_in = UserCreate(
            email=settings.FIRST_SUPERUSER,
            password=settings.FIRST_SUPERUSER_PASSWORD,
            is_superuser=True,
        )
        crud.create_user(session=session, user_create=user_in)
