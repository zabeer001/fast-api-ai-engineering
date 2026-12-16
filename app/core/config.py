from pathlib import Path
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT / '.env', extra='ignore', populate_by_name=True)
    database_url: str = Field(default='', validation_alias='AI_DATABASE_URL', repr=False)
    app_1_api_key: str = Field(default='', validation_alias='APP_1_API_KEY', repr=False)
    app_2_api_key: str = Field(default='', validation_alias='APP_2_API_KEY', repr=False)
    text_only: bool = Field(default=False, validation_alias='TEXT_ONLY')
    whatsapp_enabled: bool = Field(default=False, validation_alias='WHATSAPP_ENGINE_ENABLED')
    history_enabled: bool = Field(default=False, validation_alias='REQUEST_HISTORY_ENABLED')
    history_retention_days: int = Field(default=7, ge=1, le=90, validation_alias='REQUEST_HISTORY_RETENTION_DAYS')
    ollama_url: str = Field(default='http://ollama:11434', validation_alias='OLLAMA_URL')
    ollama_model: str = Field(default='qwen3:1.7b', validation_alias='OLLAMA_MODEL')
    ollama_digest: str = Field(default='', validation_alias='OLLAMA_MODEL_DIGEST')
    ollama_context: int = Field(default=32768, ge=8192, le=32768, validation_alias='OLLAMA_CONTEXT_LENGTH')
    embedding_model: str = Field(default='', validation_alias='AI_EMBEDDING_MODEL')
    general_model_path: str = Field(default='/models/whisper-small', validation_alias='GENERAL_MODEL_PATH')
    bengali_model_path: str = Field(default='', validation_alias='BENGALI_MODEL_PATH')
    internal_url: str = Field(default='http://transcriber:8000', validation_alias='AI_INTERNAL_URL')


def settings():
    return Settings()
