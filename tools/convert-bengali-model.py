from pathlib import Path
import json
from ctranslate2.converters import TransformersConverter
source='mozilla-ai/whisper-large-v3-turbo-bn'
converter=TransformersConverter(source,load_as_float16=True,low_cpu_mem_usage=True,copy_files=['preprocessor_config.json'])
output=converter.convert('/models/whisper-turbo-bn',quantization='int8')
from transformers import WhisperTokenizerFast
WhisperTokenizerFast.from_pretrained(source).save_pretrained(output)
Path(output,'provenance.json').write_text(json.dumps({'source':source,'license':'Apache-2.0','quantization':'int8'},indent=2))
print('CONVERTED',output,flush=True)
