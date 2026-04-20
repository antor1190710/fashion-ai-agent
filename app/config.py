"""Application settings loaded from environment variables / .env file."""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Messenger
    page_access_token: str = ""
    verify_token: str = "my_local_verify_token_123"
    app_secret: str = ""

    # Ollama
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "qwen2.5:7b"
    ollama_temperature: float = 0.4

    # App
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    database_url: str = "sqlite:///./data/agent.db"
    admin_token: str = "change_me_admin_token"

    # Business
    shop_name: str = "আপনার ফ্যাশন শপ"
    shop_currency: str = "৳"
    shop_delivery_charge_inside: int = 60
    shop_delivery_charge_outside: int = 120


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings()
