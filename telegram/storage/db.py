from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from rxconfig import config

engine = create_async_engine(config.async_db_url, hide_parameters=True)
Session = async_sessionmaker(engine, expire_on_commit=False)
