#!/bin/sh
set -eu
pip install ctranslate2==4.6.0 transformers==4.46.3 accelerate==1.1.1 huggingface_hub==0.36.0
python -u /quality/convert-bengali-model.py
