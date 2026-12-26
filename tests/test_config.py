from medrag.config import Settings
from medrag.llm import EvrenLLM


def test_defaults():
    s = Settings(_env_file=None)
    assert s.llm_model == "deepseek-v4.1-flash"
    assert s.embed_dimensions == 1024
    assert s.top_k == 5


def test_env_override(monkeypatch):
    monkeypatch.setenv("MEDRAG_TOP_K", "8")
    assert Settings(_env_file=None).top_k == 8


def test_api_anahtari_env_dosyasindan_okunur(monkeypatch, tmp_path):
    env = tmp_path / ".env"
    env.write_text("EVREN_API_KEY=dosyadan\n", encoding="utf-8")
    monkeypatch.delenv("EVREN_API_KEY", raising=False)
    monkeypatch.setitem(Settings.model_config, "env_file", str(env))
    assert EvrenLLM("http://x", "m").api_key == "dosyadan"
    assert "dosyadan" not in repr(Settings())
    monkeypatch.setenv("EVREN_API_KEY", "ortamdan")  # ortam değişkeni önceliklidir
    assert EvrenLLM("http://x", "m").api_key == "ortamdan"
