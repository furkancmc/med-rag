"""README'deki arayüz görsellerini yeniler: sahte servisli sunucuyu açar, sayfaları gezer, görüntüleri kaydeder.

Kullanım: python scripts/readme_gorselleri.py   (API anahtarı gerekmez; pip install -e ".[ui]")
Belirti soruları ve sonucu örnek yanıttır; tahlil sınıflandırması gerçek kurallardan gelir.
"""
import os
import socket
import tempfile
import threading
import time
from pathlib import Path

import uvicorn
from playwright.sync_api import Error, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
os.environ["MEDRAG_RATE_LIMIT_ENABLED"] = "0"
os.environ["MEDRAG_ACCESS_LOG"] = "0"
os.environ["MEDRAG_DATA_DIR"] = tempfile.mkdtemp()  # gerçek indeks ve model yüklenmesin

from dev_server import build_app

from medrag import config

config.Settings.model_config["env_file"] = None  # .env'deki anahtar kullanılmasın: açıklama kurallardan gelsin
os.environ.pop("EVREN_API_KEY", None)

QUESTIONS = {"emergency": False, "questions": [
    {"id": "sure", "text": "Şikâyetiniz ne zaman başladı?", "type": "single",
     "options": ["Bugün", "2-3 gün önce", "Bir haftadan uzun"], "why": "Süre, aciliyeti belirlemeye yardım eder."},
    {"id": "siddet", "text": "Ağrının şiddeti kaç?", "type": "scale"},
]}
RESULT = {
    "level": "soon", "level_label": "Birkaç gün içinde randevu alın",
    "summary": "Anlattıklarınıza göre acil bir belirti görünmüyor. Baş ağrısı iki gündür sürdüğü için önümüzdeki "
               "günlerde bir hekimle görüşmeniz uygun olur. Bu bir teşhis değildir.",
    "reasons": ["Ani başlayan şiddetli ağrı, boyun sertliği veya ateş bildirilmedi.", "Ağrı iki gündür devam ediyor."],
    "red_flags_to_watch": ["Ani ve çok şiddetli ağrı", "Ateşle birlikte boyun sertliği", "Konuşma veya görme bozukluğu"],
    "self_care": ["Sessiz ve loş bir ortamda dinlenin.", "Su içmeye ve düzenli uyumaya dikkat edin."],
    "sources": [],
}


def ask(page, text):
    page.goto("/")
    page.fill("#input", text)
    page.click("#send")
    page.locator(".msg.bot").wait_for()
    page.wait_for_selector('#chat[aria-busy="false"]')


def assess_start(page):
    page.goto("/assess")
    page.fill("#complaint", "İki gündür başım ağrıyor")
    page.fill("#age", "34")


def assess_question(page):
    assess_start(page)
    page.click("#start-btn")
    page.wait_for_selector("#step-2:not([hidden])")


def assess_result(page):
    assess_question(page)
    page.locator("#qinput button").nth(1).click()
    page.click("#next-btn")
    page.locator("#qinput .scale button").nth(3).click()
    page.click("#next-btn")
    page.wait_for_selector("#step-3:not([hidden])")


def labs_input(page):
    page.goto("/labs")
    page.locator("#test-list option").nth(20).wait_for(state="attached")
    for test, value in (("Hemoglobin", "10,8"), ("Glukoz", "126"), ("TSH", "2,1")):
        page.fill("#picker", test)
        page.click("#add-test")
        page.locator('.lab-row [data-f="value"]').last.fill(value)


def labs_result(page):
    labs_input(page)
    page.click("#interpret")
    page.wait_for_selector("#out:not([hidden])")


def labs_photo(page):
    page.goto("/labs")
    page.click("#tab-photo")


NORMAL = "Diyabetin belirtileri nelerdir?"
SHOTS = [  # (dosya, adım, telefon mu, tema, tam sayfa mı)
    ("ui/sohbet-karsilama", lambda p: p.goto("/"), True, "light", False),
    ("ui/sohbet-kaynakli-cevap", lambda p: ask(p, NORMAL), True, "light", False),
    ("ui/sohbet-acil", lambda p: ask(p, "Göğsümde şiddetli bir ağrı var ve sol kolum uyuşuyor"), True, "light", False),
    ("ui/sohbet-dogrulama", lambda p: ask(p, "Diyabet belirtilerini doğrula"), True, "light", False),
    ("ui/sohbet-koyu-tema", lambda p: ask(p, NORMAL), True, "dark", False),
    ("ui/belirti-1-sikayet", assess_start, True, "light", False),
    ("ui/belirti-2-soru", assess_question, True, "light", False),
    ("ui/belirti-3-sonuc", assess_result, True, "light", True),
    ("ui/tahlil-1-giris", labs_input, True, "light", True),
    ("ui/tahlil-2-sonuc", labs_result, True, "light", True),
    ("ui/tahlil-3-fotograf", labs_photo, True, "light", False),
    ("ui/hakkinda", lambda p: p.goto("/about"), True, "light", False),
    ("ui-pc/sohbet-karsilama-pc-light", lambda p: p.goto("/"), False, "light", False),
    ("ui-pc/sohbet-cevap-pc-dark", lambda p: ask(p, NORMAL), False, "dark", False),
    ("ui-pc/belirti-3-sonuc-pc-light", assess_result, False, "light", False),
    ("ui-pc/tahlil-2-sonuc-pc-dark", labs_result, False, "dark", False),
    ("ui-pc/hakkinda-pc-light", lambda p: p.goto("/about"), False, "light", False),
]


def launch(p):
    for channel in (None, "msedge", "chrome"):
        try:
            return p.chromium.launch(channel=channel)
        except Error:
            continue
    raise SystemExit("Tarayıcı yok: playwright install chromium")


sock = socket.socket()
sock.bind(("127.0.0.1", 0))
server = uvicorn.Server(uvicorn.Config(build_app(), log_level="warning"))
threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True).start()
while not server.started:
    time.sleep(0.02)

with sync_playwright() as pw:
    browser = launch(pw)
    for name, step, phone, scheme, full in SHOTS:
        ctx = browser.new_context(
            base_url=f"http://127.0.0.1:{sock.getsockname()[1]}", color_scheme=scheme, service_workers="block",
            viewport={"width": 390, "height": 844} if phone else {"width": 1280, "height": 800},
            device_scale_factor=2 if phone else 1,
        )
        ctx.set_default_timeout(15_000)
        page = ctx.new_page()
        page.route("**/api/assess/start", lambda r: r.fulfill(json=QUESTIONS))
        page.route("**/api/assess/finish", lambda r: r.fulfill(json=RESULT))
        step(page)
        page.wait_for_load_state("networkidle")
        page.wait_for_timeout(400)
        if full:  # yapışkan çubuklar ortada kalmasın: pencereyi sayfa boyuna büyüt
            height = page.evaluate("document.documentElement.scrollHeight")
            page.set_viewport_size({"width": page.viewport_size["width"], "height": height})
        page.evaluate("window.scrollTo(0, 0)")
        page.screenshot(path=ROOT / "docs" / "screens" / f"{name}.png")
        print(name, flush=True)
        ctx.close()
    browser.close()
server.should_exit = True
