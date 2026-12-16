import unicodedata
import json
import urllib.request
import urllib.error
from typing import Annotated, Literal
import os
import secrets
import asyncio
import io
import time
import concurrent.futures
import shutil
import tempfile
from contextlib import asynccontextmanager
from threading import Lock, Thread
from fastapi import FastAPI, File, HTTPException, UploadFile, Request, Form
from fastapi.responses import JSONResponse
from app.services import inference as engine
from fastapi import APIRouter
from pydantic import ValidationError
from fastapi.exceptions import RequestValidationError
from app.schemas.inference import AnswerJSON

router = APIRouter(tags=['Inference'])

@router.get('/health')
def health():
    return {'status': 'ok'}

@router.post('/transcribe')
def transcribe(file: UploadFile=File(...), language: Literal['bn', 'en', 'auto']=Form('bn')):
    return engine.transcribe_audio(file, language)

@router.get('/ready')
def ready():
    transcription_ready = all((getattr(engine.app.state, name, None) is not None for name in ('model', 'bengali_model')))
    model_ready = engine.model_available()
    return JSONResponse(status_code=200 if model_ready and (engine.TEXT_ONLY or transcription_ready) else 503, content={'transcription': transcription_ready, 'answer_model': model_ready})

@router.get('/capabilities')
async def capabilities():
    return {'context_contract': 6, 'whatsapp_storage_owner': 'fastapi' if __import__('memory_store').enabled() else None, 'whatsapp_fast': True, 'customer_fact_extraction': True, 'ai_metadata': True, 'memory_history_messages': 0, 'history_messages': 10, 'max_input_bytes': engine.MAX_INPUT_BYTES, 'model_context_tokens': engine.OLLAMA_NUM_CTX, 'retrieval_owner': 'fastapi', 'company_context_owner': 'fastapi', 'business_rules_owner': 'fastapi', 'brand_identity_source': 'api_key', 'answer_content_types': ['application/json', 'multipart/form-data', 'application/x-www-form-urlencoded'], 'conversation_storage_owner': 'laravel', 'silent_truncation': False}

@router.post('/answer', openapi_extra={'requestBody': {'content': {'application/json': {'schema': AnswerJSON.model_json_schema()}}}})
async def answer(text: str | None=Form(None), file: UploadFile | None=File(None), context: str=Form('', deprecated=True, description='Ignored by HTTP /answer; FastAPI retrieves approved company knowledge.'), history: str=Form('[]'), language: Literal['bn', 'en', 'auto']=Form('bn'), reply_language: Literal['auto', 'bn', 'en', 'banglish']=Form('auto'), backend_domain: Annotated[str | None, Form()]=None, instructions: Annotated[str, Form(deprecated=True, description='Ignored by HTTP /answer; business rules are server-owned.')]='', conversation_state: Annotated[str, Form()]='{}', business: Annotated[str, Form(max_length=1000)]='', ai_metadata: Annotated[str, Form(max_length=8192)]='{}', memory_mode: Annotated[bool, Form()]=False, whatsapp_fast: Annotated[bool, Form()]=False, request: Request=None):
    content_type = request.headers.get('content-type', '').split(';', 1)[0].strip().lower() if request is not None else ''
    if content_type == 'application/json' or content_type.endswith('+json'):
        try:
            payload = AnswerJSON.model_validate(await request.json())
        except (json.JSONDecodeError, UnicodeDecodeError) as error:
            raise HTTPException(400, 'Invalid JSON request body.') from error
        except ValidationError as error:
            raise RequestValidationError(error.errors()) from error
        return await engine.answer_request(file=None, request=request, **payload.engine_fields())
    return await engine.answer_request(text=text, file=file, context=context, history=history, language=language, reply_language=reply_language, backend_domain=backend_domain, instructions=instructions, conversation_state=conversation_state, business=business, ai_metadata=ai_metadata, memory_mode=memory_mode, whatsapp_fast=whatsapp_fast, request=request)

@router.post('/extract-customer-facts')
async def extract_customer_facts(request: Request):
    return await engine.extract_facts(await request.json())
