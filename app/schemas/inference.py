"""Typed JSON input for the same /answer pipeline used by multipart uploads."""
from typing import Any, Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator
import json


class AnswerJSON(BaseModel):
    model_config = ConfigDict(extra='forbid', strict=True)

    text: str = Field(min_length=1, description='Current customer question.')
    reply_language: Literal['auto', 'bn', 'en', 'banglish'] = 'auto'
    language: Literal['bn', 'en', 'auto'] = 'bn'
    history: list[dict[str, Any]] = Field(default_factory=list, max_length=10)
    ai_metadata: dict[str, str] = Field(default_factory=dict)
    conversation_state: dict[str, Any] = Field(default_factory=dict)
    business: str = Field(default='', max_length=1000)
    memory_mode: bool = False
    whatsapp_fast: bool = False
    backend_domain: str | None = Field(default=None, description='Optional assertion; must match the API key company.')
    context: str = Field(default='', deprecated=True, description='Ignored; company knowledge is retrieved by FastAPI.')
    instructions: str = Field(default='', deprecated=True, description='Ignored; business instructions are owned by FastAPI.')

    @model_validator(mode='after')
    def metadata_size(self):
        if len(json.dumps(self.ai_metadata, ensure_ascii=False).encode()) > 8192:
            raise ValueError('ai_metadata exceeds 8192 UTF-8 bytes.')
        return self

    def engine_fields(self):
        fields = self.model_dump()
        for key in ('history', 'ai_metadata', 'conversation_state'):
            fields[key] = json.dumps(fields[key], ensure_ascii=False)
        return fields
