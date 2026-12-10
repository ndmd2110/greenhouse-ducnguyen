from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    database_url: str = "sqlite:///./greenhouse.db"
    allow_sqlite_fallback: bool = True
    # Phase 12: optional broker, e.g. "mqtt://mosquitto:1883". Empty = no subscriber, no retained config.
    mqtt_broker_url: str = ""
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
