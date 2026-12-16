from pydantic import BaseModel,Field


class Incoming(BaseModel):
    business_phone_id: str = Field(min_length=1,max_length=200)
    customer_id: str = Field(min_length=1,max_length=300)
    message_id: str = Field(min_length=1,max_length=300)
    text: str = Field(min_length=1,max_length=6000)
    kind: str = Field(default='text',pattern='^(text|audio|image|document|optout)$')
    verified_phone: str | None = Field(default=None,max_length=40)
    profile_name: str | None = Field(default=None,max_length=200)

class Scope(BaseModel):
    business_phone_id: str = Field(min_length=1,max_length=200)
    customer_id: str = Field(min_length=1,max_length=300)

class Delivery(Scope):
    message_id: str = Field(min_length=1,max_length=300)
    provider_message_id: str = Field(min_length=1,max_length=300)

class Knowledge(BaseModel):
    source_key: str = Field(min_length=1,max_length=300)
    content: str = Field(min_length=1,max_length=2000)
    approved: bool = False

class Event(Delivery):
    text: str = Field(max_length=6000)
    answer: str | None = Field(default=None,max_length=6000)
    kind: str = Field(max_length=30)
    media: dict = Field(default_factory=dict)

class ProfileUpdate(Scope):
    metadata: dict = Field(default_factory=dict)

class CloseTask(Scope):
    task_id: int

class ImportProfile(Scope):
    metadata: dict = Field(default_factory=dict)
    messages: list[dict] = Field(default_factory=list,max_length=100)

class Merge(Scope):
    previous_customer_id: str = Field(min_length=1,max_length=300)

class HistoryQuery(BaseModel):
    page: int = Field(default=1,ge=1,le=10000)
    request_id: str | None = Field(default=None,max_length=36)
    errors_only: bool = False
    source: str | None = None

class CapabilityQuestion(BaseModel):
    text: str = Field(min_length=1,max_length=2000)
    language: str = Field(default='en',pattern='^(bn|en)$')
    ai_metadata: dict = Field(default_factory=dict)
