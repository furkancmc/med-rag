import json
import tarfile

import numpy as np
import pytest

from medrag import bundle
from medrag.config import Settings
from medrag.index.store import load_chunks, load_vectors, save_vectors

META = {"model": "BAAI/bge-m3", "dimensions": 1024}


def make_settings(root) -> Settings:
    return Settings(data_dir=root / "data", local_index_dir=root / "data" / "index_bge_m3")


def fill(settings, n=3):
    settings.data_dir.mkdir(parents=True)
    rows = [{"id": f"c{i}", "title": "t", "section": "", "text": f"metin {i}"} for i in range(n)]
    text = "".join(json.dumps(r) + "\n" for r in rows)
    (settings.data_dir / "chunks.jsonl").write_text(text, encoding="utf-8")
    (settings.data_dir / "raw").mkdir()
    (settings.data_dir / "raw" / "a.jsonl").write_text("{}", encoding="utf-8")
    vectors = np.eye(n, 1024, dtype="float32")
    save_vectors(settings.local_index_dir, [r["id"] for r in rows], vectors, META)


@pytest.fixture
def packed(tmp_path):
    source = make_settings(tmp_path / "kaynak")
    fill(source)
    archive = tmp_path / "p.tgz"
    sha = bundle.pack(source, archive)
    return archive, {"tag": "t1", "url": archive.as_uri(), "sha256": sha}


def test_paket_git_gel(tmp_path, packed):
    _, pin = packed
    target = make_settings(tmp_path / "hedef")
    assert bundle.fetch(target, pin) is True
    chunks = load_chunks(target.data_dir)
    assert load_vectors(target.local_index_dir, chunks, "BAAI/bge-m3", 1024).shape == (3, 1024)
    assert not (target.data_dir / "raw").exists()
    assert bundle.fetch(target, pin) is False  # zaten kurulu, yeniden indirilmez
    bundle.fetch(target, pin, raw=True)
    assert (target.data_dir / "raw" / "a.jsonl").exists()
    assert not list(target.data_dir.glob(".indirme-*"))


def test_ozeti_tutmayan_paket_mevcut_veriye_dokunmaz(tmp_path, packed):
    _, pin = packed
    target = make_settings(tmp_path / "hedef")
    fill(target, n=2)
    with pytest.raises(bundle.BundleError, match="sha256"):
        bundle.fetch(target, {**pin, "sha256": "0" * 64})
    assert len(load_chunks(target.data_dir)) == 2


def test_uyusmayan_parca_ve_indeks_paketlenmez(tmp_path):
    settings = make_settings(tmp_path)
    fill(settings)
    with (settings.data_dir / "chunks.jsonl").open("a", encoding="utf-8") as f:
        f.write(json.dumps({"id": "yeni"}) + "\n")
    with pytest.raises(ValueError, match="uyuşmuyor"):
        bundle.pack(settings, tmp_path / "p.tgz")


def test_klasor_disina_yazan_paket_reddedilir(tmp_path):
    evil = tmp_path / "e.tgz"
    (tmp_path / "x").write_text("x", encoding="utf-8")
    with tarfile.open(evil, "w:gz") as tar:
        tar.add(tmp_path / "x", "../../kacak")
    pin = {"tag": "t", "url": evil.as_uri(), "sha256": bundle.sha256_file(evil)}
    with pytest.raises(tarfile.FilterError):
        bundle.fetch(make_settings(tmp_path / "hedef"), pin)


def test_sabit_surum_dosyasi_gecerli():
    pin = bundle.read_pin()
    assert pin["url"] == f"{bundle.REPO_URL}/releases/download/{pin['tag']}/{bundle.ASSET}"
    assert len(pin["sha256"]) == 64
