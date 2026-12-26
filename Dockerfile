FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 PIP_NO_CACHE_DIR=1 PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app
COPY pyproject.toml README.md ./
COPY src ./src
# Yerel BGE-M3 için CPU torch. GPU gerekiyorsa CUDA'lı torch tabanlı bir imaj kullanın (README bölüm 7).
RUN pip install torch --index-url https://download.pytorch.org/whl/cpu \
    && pip install ".[local,vision]" && useradd --create-home --uid 10001 medrag

ENV MEDRAG_DATA_DIR=/app/data \
    MEDRAG_LOCAL_INDEX_DIR=/app/data/index_bge_m3 \
    HF_HOME=/app/hf \
    MEDRAG_EVAL_DIR=/app/eval \
    PORT=8000 \
    WEB_CONCURRENCY=1

# Parçalar + indeks (sabit sürüm, sha256 denetimli) ve BGE-M3 modeli imajın içindedir: konteyner açılışta
# hiçbir şey indirmez. Kalıcı disk yalnızca geri bildirim (/app/data/feedback) için gerekir.
RUN python -m medrag.bundle fetch \
    && python -c "from transformers import AutoModel, AutoTokenizer as T; m='BAAI/bge-m3'; T.from_pretrained(m); AutoModel.from_pretrained(m)" \
    && mkdir -p /app/data/feedback && chown medrag:medrag /app/data /app/data/feedback
ENV HF_HUB_OFFLINE=1
COPY eval/results.md eval/safety_results.md ./eval/
# uvicorn'un kendi vekil başlığı desteği ve erişim logu kapalıdır: ilki sahte X-Forwarded-For ile hız sınırını
# aşmaya, ikincisi IP ve sorgu metnini loga yazmaya yol açar. İkisini de uygulamanın ara katmanı yönetir.
# EVREN_API_KEY (sohbet LLM'i için) çalıştırırken verilir. Ters vekil arkasındaysanız MEDRAG_TRUST_PROXY_HEADERS=1 ekleyin.
USER medrag
EXPOSE 8000

# /ready: indeks ve model yüklenmiş, anahtar tanımlı mı? (/health yalnızca sürecin ayakta olduğunu söyler.)
HEALTHCHECK --interval=30s --timeout=5s --start-period=180s --retries=3 \
    CMD python -c "import os,urllib.request;urllib.request.urlopen('http://127.0.0.1:%s/ready' % os.environ.get('PORT','8000'), timeout=4)"

CMD ["sh", "-c", "exec uvicorn medrag.api.main:app --host 0.0.0.0 --port ${PORT} --workers ${WEB_CONCURRENCY} --no-proxy-headers --no-access-log"]
