from collections.abc import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.core.config import get_settings


class Base(DeclarativeBase):
    pass


def _sqlite_connect(dbapi_conn, _):
    # 允许 FastAPI 线程池与后台任务跨线程使用同一连接对象
    dbapi_conn.execute("PRAGMA journal_mode=WAL")
    dbapi_conn.execute("PRAGMA busy_timeout=10000")  # 备份/seed 子进程写库时等待而非立刻报错
    dbapi_conn.execute("PRAGMA foreign_keys=ON")


settings = get_settings()
connect_args = {"check_same_thread": False} if settings.database_url.startswith("sqlite") else {}
engine = create_engine(settings.database_abs, connect_args=connect_args, future=True)

if settings.database_abs.startswith("sqlite"):
    event.listen(engine, "connect", _sqlite_connect)

SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False, future=True)


def get_db() -> Iterator[Session]:
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()
