"""Compatibility entrypoint; run uvicorn app.main:app."""
import sys
from app.main import app
from app.services import inference as _inference
sys.modules[__name__]=_inference
