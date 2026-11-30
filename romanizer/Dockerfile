FROM python:3.10-slim
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
RUN apt-get update && apt-get install -y --no-install-recommends build-essential libgomp1 && rm -rf /var/lib/apt/lists/*
RUN pip install pip==24.0 'setuptools<70' wheel 'Cython<3' numpy==1.23.5
RUN pip install torch==2.5.1 --index-url https://download.pytorch.org/whl/cpu
RUN pip install torchaudio==2.5.1 --index-url https://download.pytorch.org/whl/cpu
RUN pip install fairseq==0.12.2 torch==2.5.1 torchaudio==2.5.1 fastapi uvicorn
COPY custom_interactive.py worker.py banglish_words.json LICENSE.IndicXlit ./
CMD ["uvicorn", "worker:app", "--host", "0.0.0.0", "--port", "8080", "--workers", "1"]
