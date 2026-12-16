"""Compatibility exports. Business logic lives under app/services."""
from app.controllers.whatsapp import router
from app.schemas.whatsapp import *
from app.services.reply_policy import capture,approved,capability_answer
from app.services.knowledge import embedding
