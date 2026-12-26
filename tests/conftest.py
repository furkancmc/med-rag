import os

from medrag.config import Settings

# Testler geliştiricinin gerçek .env dosyasını ve anahtarını görmesin: sonuçlar makineden makineye
# değişmesin ve hiçbir test yanlışlıkla gerçek API'ye gitmesin.
Settings.model_config["env_file"] = None
if os.environ.get("MEDRAG_GPU_TEST") != "1":
    os.environ.pop("EVREN_API_KEY", None)
