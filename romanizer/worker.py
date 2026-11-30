import json
from pathlib import Path
import re
import unicodedata
from contextlib import asynccontextmanager
from threading import Lock

import torch
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field
from custom_interactive import Transliterator

torch.set_num_threads(1)
lock = Lock()
NATIVE = re.compile(r'[\u0900-\u0963\u0966-\u097f\u0980-\u09ff]+')
COMMON_WORDS = {unicodedata.normalize('NFC', word): roman for word, roman in json.loads(Path('/app/banglish_words.json').read_text()).items()}
DIGITS = str.maketrans('০১২৩৪৫৬৭৮৯०१२३४५६७८९', '01234567890123456789')

@asynccontextmanager
async def lifespan(app):
    app.state.engine = Transliterator(
        '/models/corpus-bin', '/models/transformer/indicxlit.pt',
        lang_pairs_csv='bn-en,hi-en', lang_list_file='/models/lang_list.txt',
        beam=4, batch_size=32,
    )
    yield

app = FastAPI(lifespan=lifespan)

class Payload(BaseModel):
    text: str = Field(max_length=50000)

@app.get('/health')
def health():
    return {'status': 'ok'}

@app.post('/convert')
def convert(payload: Payload):
    text = unicodedata.normalize('NFC', payload.text).replace('\u200c', '').replace('\u200d', '').translate(DIGITS)
    all_words = list(dict.fromkeys(NATIVE.findall(text)))
    words = [word for word in all_words if word not in COMMON_WORDS]
    if any(len(word) > 128 for word in words):
        raise HTTPException(422, 'A Bengali word exceeds the transliteration limit.')
    replacements = {word: COMMON_WORDS[word] for word in all_words if word in COMMON_WORDS}
    with lock, torch.inference_mode():
        for start in range(0, len(words), 32):
            batch = words[start:start+32]
            encoded = [('__bn__ ' if any('\u0980' <= c <= '\u09ff' for c in word) else '__hi__ ') + ' '.join(word) for word in batch]
            output = app.state.engine.translate(encoded, nbest=1)
            hypotheses = {}
            for line in output.splitlines():
                if line.startswith('D-'):
                    identifier, _, value = line.split('\t', 2)
                    hypotheses[int(identifier[2:])] = ''.join(value.split())
            for i, word in enumerate(batch):
                value = hypotheses.get(i, '')
                if not value or not re.fullmatch(r"[a-zA-Z0-9'-]+", value):
                    raise HTTPException(503, 'Could not romanize part of the transcript.')
                replacements[word] = value
    result = NATIVE.sub(lambda match: replacements[match.group()], text).replace('।', '.')
    if NATIVE.match(text) and result and result[0].isascii() and result[0].isalpha():
        result = result[0].upper() + result[1:]
    return {'text': result}
