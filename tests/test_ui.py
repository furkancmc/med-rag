"""Tarayıcı testleri (sahte servis, API yok). Playwright ya da tarayıcı yoksa atlanır.

Kurulum: pip install -e ".[dev,ui]" && playwright install chromium   (Windows'ta kurulu Edge de kullanılır)
Ekran görüntüsü için: MEDRAG_UI_SHOTS=<klasör>
"""

import os
import socket
import sys
import threading
import time
from pathlib import Path

import pytest
import uvicorn

sync_api = pytest.importorskip("playwright.sync_api")
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))
from dev_server import build_app

PAGES = {"sohbet": "/", "belirti": "/assess", "tahlil": "/labs", "hakkinda": "/about"}
SIZES = {"mobil": (390, 844), "masaustu": (1280, 800)}
RESULT = {
    "level": "home", "level_label": "Evde izleyebilirsiniz", "summary": "Özet", "sources": [],
    "reasons": ["Birinci neden", "İkinci neden"], "red_flags_to_watch": ["Ateş"], "self_care": ["Dinlenin"],
}


def serve(app):
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    server = uvicorn.Server(uvicorn.Config(app, log_level="warning"))
    threading.Thread(target=server.run, kwargs={"sockets": [sock]}, daemon=True).start()
    while not server.started:
        time.sleep(0.02)
    return server, f"http://127.0.0.1:{sock.getsockname()[1]}"


@pytest.fixture(scope="module")
def isolated(tmp_path_factory):
    with pytest.MonkeyPatch.context() as mp:
        mp.setenv("MEDRAG_DATA_DIR", str(tmp_path_factory.mktemp("veri")))
        mp.setenv("MEDRAG_ACCESS_LOG", "0")
        mp.setenv("MEDRAG_RATE_LIMIT_ENABLED", "0")
        yield mp


@pytest.fixture(scope="module")
def base(isolated):
    server, url = serve(build_app())
    yield url
    server.should_exit = True


@pytest.fixture(scope="module")
def browser():
    with sync_api.sync_playwright() as p:
        for channel in (None, "msedge", "chrome"):
            try:
                b = p.chromium.launch(channel=channel)
                break
            except sync_api.Error:
                continue
        else:
            if os.environ.get("CI"):
                pytest.fail("CI'da tarayıcı bulunamadı")
            pytest.skip("tarayıcı yok: playwright install chromium")
        yield b
        b.close()


@pytest.fixture
def open_page(browser):
    contexts = []

    def make(size="mobil", scheme="light"):
        w, h = SIZES[size]
        ctx = browser.new_context(
            viewport={"width": w, "height": h}, color_scheme=scheme, service_workers="block"
        )
        ctx.set_default_timeout(8000)
        contexts.append(ctx)
        page = ctx.new_page()
        page.js_errors = []
        page.on("pageerror", lambda e: page.js_errors.append(str(e)))
        return page

    yield make
    for ctx in contexts:
        ctx.close()


def ask(page, text):
    n = page.locator(".msg.bot").count()
    page.fill("#input", text)
    page.click("#send")
    page.locator(".msg.bot").nth(n).wait_for()
    page.wait_for_selector('#chat[aria-busy="false"]')
    return page.locator(".msg.bot").last


@pytest.mark.parametrize("scheme", ["light", "dark"])
@pytest.mark.parametrize("size", SIZES)
@pytest.mark.parametrize("name", PAGES)
def test_sayfa_hatasiz_ve_tasmasiz_acilir(open_page, base, name, size, scheme):
    page = open_page(size, scheme)
    page.goto(base + PAGES[name], wait_until="networkidle")
    assert page.locator("#app-nav li a").count() == 4
    assert page.locator('#app-nav a[aria-current="page"]').count() == 1
    overflow = page.evaluate(
        "document.documentElement.scrollWidth - document.documentElement.clientWidth"
    )
    assert overflow <= 0 and page.js_errors == []
    if shots := os.environ.get("MEDRAG_UI_SHOTS"):
        page.screenshot(path=f"{shots}/{name}-{size}-{scheme}.png", full_page=True)


def test_sohbet_kaynaklari_yalnizca_atif_varsa_gosterir(open_page, base):
    page = open_page()
    page.goto(base)
    assert ask(page, "Diyabet nedir?").locator(".sources").is_visible()
    greeting = ask(page, "merhaba")
    assert "Merhaba" in greeting.inner_text() and not greeting.locator(".sources").is_visible()


def test_hata_ve_yarim_cevap_tekrar_denenebilir(open_page, base):
    page = open_page()
    page.goto(base)
    half = ask(page, "yarım")
    assert "Cevap yarıda kesildi" in half.inner_text()
    failed = ask(page, "hata")
    assert "cevap veremiyorum" in failed.inner_text()
    page.route("**/chat", lambda r: r.fulfill(
        content_type="text/event-stream",
        body='data: {"type":"token","text":"1. ilk\\n2. iki"}\n\ndata: {"type":"done"}\n\n'))
    failed.get_by_role("button", name="Tekrar dene").click()
    page.wait_for_selector(".msg.bot ol li >> nth=1")
    assert page.locator(".msg.user").count() == 2  # soru iki kez eklenmez
    assert not page.locator(".msg.bot").last.locator(".retry").is_visible()


def test_markdown_basliklari_ve_numaralari(open_page, base):
    page = open_page()
    page.goto(base + "/about")
    html = page.evaluate("MedRAG.renderMarkdown('## Baş\\n3. üç\\n4. dört\\n- x <b>')")
    assert html == (
        '<h4>Baş</h4><ol start="3"><li>üç</li><li>dört</li></ol><ul><li>x &lt;b&gt;</li></ul>'
    )


def test_hata_kodu_yerine_turkce_metin(open_page, base):
    page = open_page()
    page.goto(base)
    page.route("**/chat", lambda r: r.fulfill(
        status=429, json={"error": "rate_limited", "message": "Çok fazla istek gönderdiniz."}))
    text = ask(page, "soru").inner_text()
    assert "Çok fazla istek" in text and "rate_limited" not in text


def test_tahlil_erisim_koduyla_calisir_ve_genel_not_bir_kez_cikar(open_page, isolated):
    server, url = serve(build_app("kod"))
    page = open_page()
    page.goto(url + "/labs")
    page.fill("#ac-input", "kod")
    page.click("dialog button[type=submit]")
    page.locator("#test-list option").nth(20).wait_for(state="attached")
    for test, value in (("Hemoglobin", "14"), ("TSH", "2")):
        page.fill("#picker", test)
        page.click("#add-test")
        page.locator('.lab-row [data-f="value"]').last.fill(value)
    page.click("#interpret")
    page.wait_for_selector("#out:not([hidden])")
    assert page.locator("#res tr").count() == 2
    assert page.locator("#res-notes > div").count() == 1
    note = page.locator("#res-notes > div").inner_text()
    assert note and note not in page.locator("#res").inner_text()
    assert page.locator("input[type=file][capture]").count() == 0  # galeri de seçilebilsin
    server.should_exit = True


def test_belirti_sonuc_listesi_maddeli(open_page, base):
    page = open_page()
    page.route("**/api/assess/start", lambda r: r.fulfill(
        json={"emergency": False, "questions": [{"id": "q", "text": "Ne zamandır?", "type": "text"}]}))
    page.route("**/api/assess/finish", lambda r: r.fulfill(json=RESULT))
    page.goto(base + "/assess")
    page.fill("#complaint", "burun akıntısı")
    page.click("#start-btn")
    page.click("#next-btn")
    page.wait_for_selector("#step-3:not([hidden])")
    style = page.locator("#reasons").evaluate(
        "e => [getComputedStyle(e).listStyleType, getComputedStyle(e).borderTopWidth]"
    )
    assert style == ["disc", "0px"]


def test_hakkinda_olcum_ozeti_gorunur(open_page, base):
    page = open_page()
    page.goto(base + "/about")
    page.wait_for_selector("#eval-section:not([hidden])")
    assert "güvenlik senaryosu geçti" in page.locator("#eval-box").inner_text()


def test_masaustunde_tahlil_kartlari_ust_uste_binmez(open_page, base):
    page = open_page("masaustu")
    page.goto(base + "/labs")
    page.locator("#test-list option").nth(20).wait_for(state="attached")
    for test, value in (("Hemoglobin", "10,8"), ("Glukoz", "126"), ("TSH", "2,1")):
        page.fill("#picker", test)
        page.click("#add-test")
        page.locator('.lab-row [data-f="value"]').last.fill(value)
    page.click("#interpret")
    page.wait_for_selector("#out:not([hidden])")
    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
    gap = page.evaluate(
        "document.getElementById('med-file').closest('section').getBoundingClientRect().top"
        " - document.getElementById('out').getBoundingClientRect().bottom"
    )
    assert gap >= 0
