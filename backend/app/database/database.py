import logging

from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from app.core.setting import settings

logger = logging.getLogger("Database")

engine = create_engine(
    f"{settings.DB_URL}", pool_pre_ping=True, pool_size=15, max_overflow=20
)


@event.listens_for(engine, "connect")
def on_connect(conn, conn_record):
    logger.info("Database connection established")


@event.listens_for(engine, "close")
def on_close(conn, conn_record):
    logger.info("Database connection closed")


@event.listens_for(engine, "checkout")
def on_checkout(conn, conn_record, conn_proxy):
    logger.info("Database connection checked out")


SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()