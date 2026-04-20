"""Shared pytest fixtures."""

from __future__ import annotations

import os
import tempfile

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.catalog import Catalog
from app.config import Settings
from app.db import Base


@pytest.fixture()
def settings() -> Settings:
    return Settings(
        page_access_token="",
        verify_token="test_verify",
        app_secret="",
        ollama_base_url="http://127.0.0.1:11434",
        ollama_model="qwen2.5:7b",
        shop_name="টেস্ট শপ",
        shop_currency="৳",
        shop_delivery_charge_inside=60,
        shop_delivery_charge_outside=120,
    )


@pytest.fixture()
def db_session():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    engine = create_engine(f"sqlite:///{path}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    session = Session()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()
        os.unlink(path)


@pytest.fixture()
def catalog() -> Catalog:
    return Catalog.load()
