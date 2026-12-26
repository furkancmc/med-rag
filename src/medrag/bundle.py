"""Sürümlü veri paketi: parçalar + BGE-M3 indeksi + ham veri tek bir GitHub Release dosyasında.

Parça listesi ile indeks birbirine bağlıdır (biri değişince diğeri geçersiz olur); bu yüzden birlikte
sürümlenir. Uygulamanın kullandığı sürüm `data_release.json` içinde sha256 ile sabittir.

    python -m medrag.bundle fetch               # sabit sürümü indir (parçalar + indeks)
    python -m medrag.bundle pack --out p.tgz    # yerel veriden paket üret
    python -m medrag.bundle pin ETIKET p.tgz    # data_release.json'u yeni pakete çevir
"""

import argparse
import hashlib
import json
import os
import shutil
import tarfile
import tempfile
import urllib.request
from pathlib import Path

from medrag.config import Settings, get_settings
from medrag.index.store import load_chunks, load_vectors

PIN_PATH = Path(__file__).with_name("data_release.json")
REPO_URL = "https://github.com/furkancmc/med-rag"
ASSET = "medrag-veri.tgz"
INDEX_FILES = ("ids.json", "hashes.json", "vectors.npy", "scales.npy", "meta.json")
MARKER = "release.json"  # indeks klasöründe: hangi paket kurulu


class BundleError(RuntimeError):
    """Paket indirilemedi, bozuk ya da eksik."""


def sha256_file(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def read_pin(path: Path = PIN_PATH) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def write_pin(tag: str, bundle: Path, path: Path = PIN_PATH) -> dict:
    url = f"{REPO_URL}/releases/download/{tag}/{ASSET}"
    pin = {"tag": tag, "url": url, "sha256": sha256_file(bundle)}
    path.write_text(json.dumps(pin, indent=2) + "\n", encoding="utf-8", newline="\n")
    return pin


def pack(settings: Settings, out: Path) -> str:
    """Yerel parçaları, indeksi ve ham veriyi paketler; önce birbirleriyle uyuştuklarını doğrular."""
    index_dir = settings.local_index_dir
    load_vectors(
        index_dir,
        load_chunks(settings.data_dir),
        settings.local_embed_model,
        settings.local_embed_dimensions,
    )
    with tarfile.open(out, "w:gz") as tar:
        tar.add(settings.data_dir / "chunks.jsonl", "chunks.jsonl")
        for name in INDEX_FILES:
            if (index_dir / name).exists():
                tar.add(index_dir / name, f"index/{name}")
        if (settings.data_dir / "raw").is_dir():
            tar.add(settings.data_dir / "raw", "raw")
    return sha256_file(out)


def is_installed(settings: Settings, pin: dict) -> bool:
    marker = settings.local_index_dir / MARKER
    if not marker.exists() or not (settings.data_dir / "chunks.jsonl").exists():
        return False
    return json.loads(marker.read_text(encoding="utf-8")).get("sha256") == pin["sha256"]


def fetch(settings: Settings, pin: dict, *, raw: bool = False, force: bool = False) -> bool:
    """Sabit sürümü indirir, özetini doğrular ve yerine koyar. Zaten kuruluysa False döner."""
    if is_installed(settings, pin) and not raw and not force:
        return False
    data_dir = settings.data_dir
    data_dir.mkdir(parents=True, exist_ok=True)
    # Geçici klasör veri klasörünün içinde: os.replace aynı diskte kalsın.
    with tempfile.TemporaryDirectory(dir=data_dir, prefix=".indirme-") as tmp_name:
        tmp = Path(tmp_name)
        archive = tmp / ASSET
        try:
            with urllib.request.urlopen(pin["url"], timeout=60) as resp, archive.open("wb") as f:
                shutil.copyfileobj(resp, f)
        except OSError as e:
            raise BundleError(f"veri paketi indirilemedi ({pin['url']}): {e}") from e
        if sha256_file(archive) != pin["sha256"]:
            raise BundleError("veri paketinin sha256 özeti tutmuyor; dosya bozuk ya da değiştirilmiş")
        content = tmp / "icerik"
        with tarfile.open(archive) as tar:
            tar.extractall(content, filter="data")
        _install(content, settings, pin, raw)
    return True


def _install(content: Path, settings: Settings, pin: dict, raw: bool) -> None:
    index_dir = settings.local_index_dir
    index_dir.mkdir(parents=True, exist_ok=True)
    # İşaret önce silinir, en son yazılır: yarıda kalan kurulum "kurulu" görünmesin.
    (index_dir / MARKER).unlink(missing_ok=True)
    os.replace(content / "chunks.jsonl", settings.data_dir / "chunks.jsonl")
    for name in INDEX_FILES:
        if (content / "index" / name).exists():
            os.replace(content / "index" / name, index_dir / name)
        else:
            (index_dir / name).unlink(missing_ok=True)
    if raw:
        shutil.copytree(content / "raw", settings.data_dir / "raw", dirs_exist_ok=True)
    (index_dir / MARKER).write_text(json.dumps(pin), encoding="utf-8")


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="python -m medrag.bundle")
    sub = parser.add_subparsers(dest="cmd", required=True)
    f = sub.add_parser("fetch", help="sabit veri sürümünü indir")
    f.add_argument("--raw", action="store_true", help="ham veriyi de aç (yeniden üretim için)")
    f.add_argument("--force", action="store_true", help="kurulu olsa da yeniden indir")
    p = sub.add_parser("pack", help="yerel veriden paket üret")
    p.add_argument("--out", type=Path, default=Path(ASSET))
    n = sub.add_parser("pin", help="data_release.json'u bu pakete sabitle")
    n.add_argument("tag")
    n.add_argument("file", type=Path)
    args = parser.parse_args(argv)
    settings = get_settings()
    if args.cmd == "pack":
        print("paket:", args.out, "sha256:", pack(settings, args.out))
    elif args.cmd == "pin":
        print("sabitlendi:", write_pin(args.tag, args.file))
    else:
        pin = read_pin()
        try:
            done = fetch(settings, pin, raw=args.raw, force=args.force)
        except BundleError as e:
            raise SystemExit(f"HATA: {e}") from e
        print(f"veri sürümü {pin['tag']}:", "kuruldu" if done else "zaten kurulu")


if __name__ == "__main__":
    main()
