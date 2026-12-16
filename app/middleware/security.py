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


class BodyLimitMiddleware:

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http':
            return await self.app(scope, receive, send)
        headers = dict(scope.get('headers', []))
        try:
            oversized = int(headers.get(b'content-length', b'0')) > engine.MAX_AUDIO_BYTES
        except ValueError:
            oversized = True
        if oversized:
            return await JSONResponse(status_code=413, content={'detail': 'Request exceeds 20 MB.'})(scope, receive, send)
        received = 0

        async def limited_receive():
            nonlocal received
            message = await receive()
            received += len(message.get('body', b''))
            if received > engine.MAX_AUDIO_BYTES:
                raise HTTPException(413, 'Request exceeds 20 MB.')
            return message
        await self.app(scope, limited_receive, send)

async def authenticate(request: Request, call_next):
    if request.url.path != '/health':
        authorization = request.headers.get('authorization', '')
        scheme, _, token = authorization.partition(' ')
        valid = False
        for key in request.app.state.api_keys:
            valid = secrets.compare_digest(token.encode(), key.encode()) or valid
        if scheme.lower() != 'bearer' or not valid:
            return JSONResponse(status_code=401, content={'detail': 'Invalid API key'}, headers={'WWW-Authenticate': 'Bearer'})
    tenant_keys = list(zip(('api.zaxcode.com', 'api.glifnode.com'), request.app.state.api_keys))
    matches = [domain for domain, key in tenant_keys if secrets.compare_digest(token.encode(), key.encode())] if request.url.path != '/health' else []
    request.state.ai_tenant = matches[0] if len(matches) == 1 else None
    return await call_next(request)
