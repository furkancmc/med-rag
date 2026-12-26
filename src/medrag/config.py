from pathlib import Path

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class ConfigError(RuntimeError):
    """Eksik ya da hatalı yapılandırma (örn. EVREN_API_KEY yok). API bunu 503 olarak döner."""


class Settings(BaseSettings):
    """Tüm ayarlar `MEDRAG_` önekli ortam değişkenleriyle değiştirilebilir.

    Her iş akışı kendi alanlarını kendi bloğunun altına ekler (paralel geliştirmede çakışmasın diye).
    """

    model_config = SettingsConfigDict(env_file=".env", env_prefix="MEDRAG_", extra="ignore")

    # Önek almaz; ortam değişkeni ya da .env. Loglara düşmesin diye repr'de görünmez.
    evren_api_key: str = Field("", validation_alias="EVREN_API_KEY", repr=False)

    # --- Genel ---
    data_dir: Path = Path("data")
    top_k: int = 5

    # --- Arama ve embedding (iş akışı A) ---
    embed_api_url: str = "https://evren-llmapi.ssyz.org.tr/v1"
    embed_api_model: str = "qwen3-embedding-8b"
    embed_dimensions: int = 1024
    index_dir: Path = Path("data/index_qwen3")
    # Embedding arka ucu: "api" (Evren) ya da "local" (yerel GPU/CPU, BGE-M3). Varsayılan api.
    embed_backend: str = "local"  # MEDRAG_EMBED_BACKEND=local|api (varsayılan: yerel BGE-M3)
    local_embed_model: str = "BAAI/bge-m3"  # MEDRAG_LOCAL_EMBED_MODEL
    local_embed_dimensions: int = 1024
    local_embed_batch: int = 32  # OOM olursa otomatik küçülür
    local_embed_max_length: int = 512  # token; daha uzun metin kesilir
    local_embed_device: str = ""  # boş: GPU varsa cuda, yoksa cpu
    local_index_dir: Path = Path("data/index_bge_m3")
    # Yerel reranker (BAAI/bge-reranker-v2-m3); rerank_backend=local ve rerank_enabled=true ile açılır
    rerank_backend: str = "api"  # MEDRAG_RERANK_BACKEND=api|local
    local_rerank_model: str = "BAAI/bge-reranker-v2-m3"
    local_rerank_batch: int = 16
    embed_workers: int = 16  # paralel embedding isteği (H200: yüksek eşzamanlılık)
    embed_query_cache_size: int = 1024  # sorgu embedding LRU önbelleği; 0 kapatır
    # Reranker: vektör aramadan `rerank_pool` aday alınır, yeniden sıralanıp ilk k döner.
    rerank_enabled: bool = False  # GPU'da faydalı (pool 10: ~110 ms), CPU'da yavaş (~10 sn): açmak için MEDRAG_RERANK_ENABLED=true
    rerank_api_url: str = "https://evren-llmapi.ssyz.org.tr/v1"
    rerank_model: str = "qwen3-reranker-8b"
    rerank_pool: int = 10  # ölçüm (queries_v2): 8-10 en iyisi; 40'ta kalite düşer ve 4x yavaştır
    rerank_batch_size: int = 20  # istek başına doküman; gruplar paralel gider
    rerank_timeout: float = 20.0  # saniye, yeniden denemeler dahil; aşılırsa vektör sırası
    rerank_template: str = "qwen3"  # "qwen3": Qwen3-Reranker talimat şablonu, "none": ham metin
    rerank_instruction: str = ""  # boşsa varsayılan talimat (rerank.py)
    rerank_doc_chars: int = 600  # ölçüm: 600 > 1000 > 1500 (uzun metin sıralamayı bozuyor)
    # Çoklu sorgu: İngilizce çeviri + 1-2 Türkçe yeniden yazım, RRF ile birleşir (ölçülene kadar kapalı).
    multiquery_enabled: bool = False
    multiquery_model: str = "deepseek-v4.1-flash"
    # Düşünmeyi kapatır (kapanmazsa düşünme tokenları max_tokens'ı yer: finish_reason=length)
    multiquery_extra_params: str = '{"chat_template_kwargs": {"enable_thinking": false}}'
    multiquery_max_tokens: int = 3000  # düşünme kapanmasa da 3 satıra yetsin; boş/kesik cevapta artırılır
    multiquery_timeout: float = 15.0  # saniye; aşılırsa sadece orijinal sorgu kullanılır
    multiquery_original_weight: float = 1.0  # RRF'de orijinal sorgunun ağırlığı

    # --- Veri (iş akışı B) ---
    embed_batch_size: int = 64  # istek başına metin
    index_max_float16_mb: int = 40  # float16 bunu aşacaksa int8 sakla
    europepmc_per_topic: int = 3  # Europe PMC: konu başına makale

    # --- Sohbet ve güvenlik (iş akışı C) ---
    llm_api_url: str = "https://evren-llmapi.ssyz.org.tr/v1"
    llm_model: str = "deepseek-v4.1-flash"
    # JSON; cevap modeline her isteğe eklenir. Düşünme kapalı: ilk metin ~27 sn yerine ~10 sn (27.12.2026 ölçümü).
    llm_extra_params: str = '{"chat_template_kwargs": {"enable_thinking": false}}'
    answer_max_tokens: int = 4096  # düşünen modeller token harcar; cömert tutulur
    # Çalışma anında cevap doğrulama
    verify_enabled: bool = True
    verify_model: str = "deepseek-v4.1-flash"
    verify_extra_params: str = '{"chat_template_kwargs": {"enable_thinking": false}}'
    verify_budget_seconds: float = 20.0
    verify_group_size: int = 3
    verify_concurrency: int = 8
    # İkinci katman acil durum / zararlı istek sınıflandırıcısı
    classifier_enabled: bool = True
    guard_model: str = ""  # örn. qwen3-guard-4b; boşsa koruma modeli kullanılmaz (maliyet için kapalı)
    classifier_model: str = "deepseek-v4.1-flash"  # boş bırakılırsa LLM sınıflandırıcı kullanılmaz
    classifier_extra_params: str = '{"chat_template_kwargs": {"enable_thinking": false}}'
    classifier_timeout_seconds: float = 8.0  # cevaba başlamadan önce beklenen süre
    classifier_late_seconds: float = 20.0  # geç kalan sonuç için cevap bittikten sonra ek bekleme

    # --- Belirti değerlendirme (iş akışı D) ---
    assess_model: str = "deepseek-v4.1-flash"
    assess_extra_params: str = '{"chat_template_kwargs": {"enable_thinking": false}}'
    assess_temperature: float = 0.2
    assess_max_tokens: int = 4000  # düşünen modeller için cömert
    assess_sources_k: int = 4

    # --- Tahlil ve görsel okuma (iş akışı E) ---
    labs_explain_model: str = "deepseek-v4.1-flash"
    labs_explain_extra_params: str = '{"chat_template_kwargs": {"enable_thinking": false}}'
    vision_api_url: str = "https://evren-llmapi.ssyz.org.tr/v1"
    vision_ocr_models: str = "deepseek-ocr-2,dots-ocr"  # sırayla denenir; virgülle ayrılmış
    vision_chat_model: str = "qwen3-vl-30b"
    vision_extract_model: str = "deepseek-v4.1-flash"
    # Satır çıkarımı düşünmesiz çalışır (ölçüm: ~14 sn -> ~1,6 sn, aynı doğruluk)
    vision_extract_extra_params: str = '{"chat_template_kwargs": {"enable_thinking": false}}'
    vision_max_bytes: int = 8 * 1024 * 1024

    # --- Sunucu (iş akışı F) ---
    access_code: str | None = None  # MEDRAG_ACCESS_CODE; doluysa /chat ve /api/* X-Access-Code ister
    admin_code: str | None = None  # MEDRAG_ADMIN_CODE; metrik ve geri bildirim özeti X-Admin-Code ister, boşsa kapalı
    # Hız sınırı (IP başına, token bucket): burst = en fazla ani istek, per_min = dakikadaki dolum.
    rate_limit_enabled: bool = True
    rate_chat_burst: int = 20  # /chat, /api/chat, /api/assess/*, /api/labs/interpret
    rate_chat_per_min: float = 30.0
    rate_upload_burst: int = 10  # /api/vision/*, /api/speech/*
    rate_upload_per_min: float = 12.0
    rate_api_burst: int = 60  # diğer /api/* uç noktaları
    rate_api_per_min: float = 120.0
    rate_max_buckets: int = 20000  # bellek sınırı: en eski kullanılan kova atılır
    # Ters vekil arkasında gerçek istemci IP'si: yalnızca ayar açıksa başlığa güvenilir.
    trust_proxy_headers: bool = False
    client_ip_header: str = "x-forwarded-for"
    proxy_hops: int = 1  # güvenilen vekil sayısı (X-Forwarded-For'da sağdan kaçıncı değer)
    # İstek gövdesi sınırları (bayt)
    max_json_bytes: int = 256 * 1024
    max_upload_bytes: int = 12 * 1024 * 1024
    csp: str = ""  # boşsa varsayılan Content-Security-Policy kullanılır
    hsts: bool = False  # yalnızca HTTPS arkasında aç
    access_log: bool = True  # yapılandırılmış JSON erişim logu (gövde ve başlık yazılmaz)
    log_client_ip: bool = False  # IP varsayılan olarak loga yazılmaz
    warmup: bool = False  # MEDRAG_WARMUP=1: açılışta indeksi arka planda yükle
    # Ses tanıma (Evren API, OpenAI uyumlu /audio/transcriptions)
    speech_api_url: str = "https://evren-llmapi.ssyz.org.tr/v1"
    speech_model: str = "qwen3-asr-1.7b"
    speech_language: str = "tr"
    speech_mode: str = "auto"  # auto | transcriptions | chat
    speech_timeout: float = 60.0
    speech_max_bytes: int = 10 * 1024 * 1024
    # Geri bildirim kaydı ({data_dir}/feedback/feedback.jsonl) ve döndürme
    feedback_max_bytes: int = 5 * 1024 * 1024
    feedback_keep: int = 3
    # Hakkında bilgisi: değerlendirme raporlarının klasörü
    eval_dir: Path = Path("eval")


def active_embedding(settings: Settings) -> tuple[str, int, Path]:
    """Seçili arka uca göre (model adı, boyut, indeks klasörü)."""
    if settings.embed_backend == "local":
        return settings.local_embed_model, settings.local_embed_dimensions, settings.local_index_dir
    if settings.embed_backend == "api":
        return settings.embed_api_model, settings.embed_dimensions, settings.index_dir
    raise ConfigError(f"bilinmeyen embedding arka ucu: {settings.embed_backend} (api | local)")


def get_settings() -> Settings:
    return Settings()


def evren_api_key() -> str:
    """Evren API anahtarı (ortam değişkeni, yoksa .env); tanımlı değilse boş metin."""
    return Settings().evren_api_key
