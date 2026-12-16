from contextlib import asynccontextmanager
from fastapi import FastAPI,Request
from fastapi.responses import JSONResponse
from sqlalchemy.exc import SQLAlchemyError
from app.core.config import Settings
from app.services import inference as engine
from app.controllers import inference as inference_controller
from app.controllers.whatsapp import router as whatsapp_router
from app.middleware.security import BodyLimitMiddleware,authenticate
@asynccontextmanager
async def lifespan(app: FastAPI):
    config = Settings()
    app.state.api_keys = (config.app_1_api_key, config.app_2_api_key)
    if not all(app.state.api_keys):
        raise RuntimeError('API keys must be configured')
    if engine.TEXT_ONLY:
        app.state.model = app.state.bengali_model = None
        yield
        return
    app.state.model = engine.WhisperModel(config.general_model_path, device='cpu', compute_type='int8', cpu_threads=2, num_workers=1, local_files_only=True)
    bengali_path = (config.bengali_model_path or config.general_model_path)
    if bengali_path == config.general_model_path:
        app.state.bengali_model = app.state.model
    else:
        app.state.bengali_model = engine.WhisperModel(bengali_path, device='cpu', compute_type='int8', cpu_threads=2, num_workers=1, local_files_only=True)
    yield

app=FastAPI(lifespan=lifespan)
engine.app=app
app.include_router(inference_controller.router)
app.include_router(whatsapp_router)
app.add_middleware(BodyLimitMiddleware)
app.middleware('http')(authenticate)

@app.exception_handler(SQLAlchemyError)
async def database_unavailable(request:Request,error:SQLAlchemyError):
    return JSONResponse(status_code=503,content={'detail':'Customer database is temporarily unavailable.'})

from app.middleware.request_history import install
install(app)
# Preserve the existing main-module import surface for integrations and tests.
for name in ['answer', 'capabilities', 'extract_customer_facts', 'health', 'ready', 'transcribe']:
    setattr(engine,name,getattr(inference_controller,name))
engine.lifespan=lifespan
engine.authenticate=authenticate
engine.BodyLimitMiddleware=BodyLimitMiddleware
