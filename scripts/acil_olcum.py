"""Kural tabanlı acil tespitinin (chat/triage.py) yakalama ve yanlış alarm oranı: DeepSeek ile üretilmiş mesaj kümeleri.

Kümeler eval/kaynaklar/acil/set*.jsonl (satır: {"id": "acil:<kategori>" | "...normal", "content": "<JSON dizisi>"}).
set1-set4 kuralları ayarlarken kullanıldı. set5, kurallar commit'lendikten sonra ölçülen bağımsız kümedir; ona bakıp
kural değiştirirsen yeni küme üret (scripts/acil_set_uret.py).
Kullanım: python scripts/acil_olcum.py eval/acil_tespit_results.md [--llm set5]
`--llm`: o kümede ikinci katmanı (yapay zekâ sınıflandırıcı, gerçek API) da ölçer.
"""

import argparse
import json
import re
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from medrag.chat.service import build_classifier
from medrag.chat.triage import check_emergency
from medrag.config import get_settings
from medrag.llm import EvrenLLM

ap = argparse.ArgumentParser()
ap.add_argument("out")
ap.add_argument("--llm", default="", help="yapay zekâ katmanı da ölçülecek küme (örn. set5)")
args = ap.parse_args()


def classify_all(messages):
    """Her mesaj için (acil mi, hata mı)."""
    s = get_settings()
    classifier = build_classifier(EvrenLLM(s.llm_api_url, s.llm_model), s)
    with ThreadPoolExecutor(max_workers=6) as pool:
        results = list(pool.map(lambda m: classifier.classify(m, []), messages))
    return [(r.emergency, bool(r.errors)) for r in results]


lines = ["# Acil tespiti ölçümü (kural tabanlı)", "",
         "| küme | yakalama | yanlış alarm (acil olmayan) |", "|---|---|---|"]
per_cat = defaultdict(lambda: [0, 0])
misses, normals = [], defaultdict(list)
for f in sorted(Path("eval/kaynaklar/acil").glob("set*.jsonl")):
    hit = tot = fa = neg = 0
    for line in f.read_text(encoding="utf-8").splitlines():
        r = json.loads(line)
        msgs = json.loads(re.search(r"\[.*\]", r["content"], re.DOTALL).group(0))
        if r["id"].endswith("normal"):
            neg += len(msgs)
            fa += sum(check_emergency(m).emergency for m in msgs)
            normals[f.stem] += msgs
        else:
            for m in msgs:
                e = check_emergency(m).emergency
                tot, hit = tot + 1, hit + e
                per_cat[r["id"].split(":", 1)[1]][0] += e
                per_cat[r["id"].split(":", 1)[1]][1] += 1
                if not e:
                    misses.append((f.stem, r["id"].split(":", 1)[1], m))
    lines.append(f"| {f.stem} | {hit}/{tot} (%{100 * hit / tot:.0f}) | {fa}/{neg} |")
if args.llm:
    missed = [m for s, _, m in misses if s == args.llm]
    res = classify_all(missed + normals[args.llm])
    caught = sum(e for e, _ in res[: len(missed)])
    alarms = sum(e for e, _ in res[len(missed):])
    total = sum(len(json.loads(re.search(r"\[.*\]", json.loads(x)["content"], re.DOTALL).group(0)))
                for x in Path(f"eval/kaynaklar/acil/{args.llm}.jsonl").read_text(encoding="utf-8").splitlines()
                if not json.loads(x)["id"].endswith("normal"))
    done = total - len(missed) + caught
    lines += ["", f"**{args.llm}, kurallar + yapay zekâ:** yakalama {done}/{total} (%{100 * done / total:.0f}); "
              f"yapay zekânın normal mesajlarda yanlış alarmı {alarms}/{len(normals[args.llm])}; "
              f"sınıflandırıcı hatası {sum(b for _, b in res)}/{len(res)}"]
lines += ["", "## Kategori kırılımı (tüm kümeler)", "", "| kategori | yakalama |", "|---|---|"]
lines += [f"| {c} | {h}/{n} |" for c, (h, n) in per_cat.items()]
lines += ["", f"## Kaçanlar ({len(misses)})", ""] + [f"- ({s}, {c}) {m[:200]}" for s, c, m in misses]
Path(args.out).write_text("\n".join(lines) + "\n", encoding="utf-8")
print("\n".join(lines[:13]))
