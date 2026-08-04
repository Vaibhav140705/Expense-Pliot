from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str
    app_version: str
    debug: bool
    

    api_v1_prefix: str

    database_url: str

    model_config = SettingsConfigDict(
        env_file=".env",
        case_sensitive=False,
    )

    jwt_secret_key: str
    jwt_algorithm: str
    access_token_expire_minutes: int


settings = Settings()