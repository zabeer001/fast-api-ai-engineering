import re

from app.database.session import session_scope
from app.repositories.customers import CustomerRepository
from app.services.inference import validate_memory_updates


BANGLISH = re.compile(
    r"\b(?:ami|amar|amr|amader|apni|apnar|apnara|apnader|ki|kivabe|kibhabe|"
    r"koto|korben|koren|korte|parben|chai|lagbe|dorkar|ache|hobe|den|"
    r"banan|bhalo|dhonnobad|keno|janaben|jonno|niye|sathe)\b",
    re.IGNORECASE,
)
AMBIGUOUS = re.compile(r"(?:hi|hello|hey|ok|okay|yes|no|sure|thanks|thank you|[\d +().-]+)[.!?\s]*", re.IGNORECASE)
LANGUAGES = {'bn', 'en', 'banglish'}
FACTS = {'name', 'business', 'location', 'automation_need', 'phone', 'language'}


def reply_language(text, saved):
    if re.search(r'[\u0980-\u09ff]', text):
        return 'bn'
    if BANGLISH.search(text):
        return 'banglish'
    if AMBIGUOUS.fullmatch(text.strip()) or not re.search(r'[A-Za-z]', text):
        return saved if saved in LANGUAGES else 'en'
    return 'en'


def load_facts(tenant, payload):
    with session_scope() as session:
        conversation = CustomerRepository(session).scope(tenant, payload.business_phone_id, payload.customer_id)
        return {
            field: value for field, value in conversation.ai_metadata.items()
            if field in FACTS and isinstance(value, str) and value.strip() and
            len(value) <= (1000 if field == 'automation_need' else 500) and
            (field != 'language' or value in LANGUAGES)
        }


def save_facts(tenant, payload, snapshot, language, updates):
    grounded = validate_memory_updates(updates, payload.text)
    changes = {
        field: update['value']
        for field, update in grounded.items()
        if field != 'phone' or re.fullmatch(r'\+?[0-9 ()-]{8,40}', update['value'])
    }
    if payload.verified_phone and re.fullmatch(r'\+?[0-9 ()-]{8,40}', payload.verified_phone):
        changes.setdefault('phone', payload.verified_phone)
    changes['language'] = language
    with session_scope() as session:
        repository = CustomerRepository(session)
        conversation = repository.scope(tenant, payload.business_phone_id, payload.customer_id)
        facts = dict(conversation.ai_metadata)
        sources = dict(conversation.sources)
        latest_message_id = repository.latest_message_id(conversation.id)
        for field, value in changes.items():
            # Keep a newer profile edit made while the model was answering.
            if facts.get(field) == snapshot.get(field) and facts.get(field) != value:
                facts[field] = value
                sources[field] = latest_message_id
        conversation.ai_metadata = facts
        conversation.sources = sources
