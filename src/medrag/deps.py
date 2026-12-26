"""Paylaşılan, tembel yüklenen bağımlılıklar.

API rotaları bunları FastAPI `Depends` ile kullanır; testlerde `app.dependency_overrides` ile
sahte nesnelerle değiştirilir. İndeks ve istemciler ilk kullanımda bir kez oluşturulur.
"""

import threading
from collections.abc import Callable
from functools import lru_cache
from typing import Any

from medrag.config import Settings, active_embedding

_lock = threading.RLock()  # fabrikalar birbirini çağırır (chat_service -> retriever); Lock kendini kilitlerdi
_cache: dict[str, Any] = {}
_warming = threading.Lock()


@lru_cache
def get_settings() -> Settings:
    return Settings()


def _once(name: str, factory: Callable[[], Any]) -> Any:
    if name not in _cache:
        with _lock:
            if name not in _cache:
                _cache[name] = factory()
    return _cache[name]


def get_retriever():
    from medrag.retrieve import load_retriever

    return _once("retriever", lambda: load_retriever(get_settings()))


def get_llm():
    from medrag.llm import EvrenLLM

    settings = get_settings()
    return _once("llm", lambda: EvrenLLM(settings.llm_api_url, settings.llm_model))


def get_chat_service():
    from medrag.chat.service import ChatService

    return _once(
        "chat_service", lambda: ChatService(get_retriever(), get_llm(), get_settings().top_k)
    )


def is_ready() -> bool:
    return "retriever" in _cache


def warm_up() -> None:
    """İndeksi ve embedding modelini yükler: ilk kullanıcı beklemesin, eksik varsa açılışta görünsün."""
    get_retriever().search("ısınma", 1)
    _cache["warm"] = True


def start_warm_up() -> None:
    """`warm_up`'ı arka planda bir kez çalıştırır; sürüyorsa yenisini başlatmaz."""

    def run() -> None:
        try:
            warm_up()
        except Exception as e:  # noqa: BLE001 - ısınma hatası sunucuyu düşürmemeli
            print(f"ısınma başarısız: {type(e).__name__}: {e}", flush=True)
        finally:
            _warming.release()

    if _warming.acquire(blocking=False):
        threading.Thread(target=run, name="medrag-warmup", daemon=True).start()


def readiness() -> str:
    """Sohbet cevap verebilir mi: `ready`, `loading` ya da eksik olan parça."""
    settings = get_settings()
    if not settings.evren_api_key:
        return "api_key_missing"
    if "warm" in _cache:
        return "ready"
    if not (active_embedding(settings)[2] / "meta.json").exists():
        return "index_missing"
    start_warm_up()
    return "loading"


def reset() -> None:
    """Testler için: önbelleği temizler."""
    _cache.clear()
    get_settings.cache_clear()
