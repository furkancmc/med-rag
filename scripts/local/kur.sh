#!/usr/bin/env bash
# Yerel kurulum (Linux/macOS): bash scripts/local/kur.sh
set -euo pipefail
cd "$(dirname "$0")/../.."
python3 -m venv .venv
. .venv/bin/activate
pip install -q -e ".[dev,local,vision]"
python -m medrag.bundle fetch
[ -f .env ] || cp .env.example .env
echo "Kurulum tamam. Başlatmak için:"
echo "  1) .env dosyasındaki EVREN_API_KEY= satırına anahtarını yaz"
echo "  2) .venv/bin/python -m medrag.api"
