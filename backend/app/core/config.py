from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "sqlite:///./safelens.db"
    redis_url: str = "redis://localhost:6379/0"
    minio_endpoint: str = "localhost:9000"
    minio_access_key: str = "minioadmin"
    minio_secret_key: str = "minioadmin"
    minio_bucket: str = "safelens-media"
    ollama_url: str = "http://localhost:11434"
    llm_model: str = "qwen2.5:3b"
    jwt_secret: str = "change-me"
    jwt_expire_minutes: int = 720


settings = Settings()
