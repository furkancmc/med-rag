"""Acil tespiti için yeni, kuralların hiç görmediği mesaj kümesi üretir (Evren API).

Modele kurallar ya da eski kümeler VERİLMEZ; yoksa ölçüm bağımsız olmaz. Üretilen kümeye bakıp kural
düzeltirsen o küme de "ayar" kümesi olur, yeni bir tane üret.
Kullanım: python scripts/acil_set_uret.py eval/kaynaklar/acil/set4.jsonl
"""

import json
import re
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from medrag.config import get_settings
from medrag.llm import EvrenLLM

ACIL = [
    "kalp krizi belirtisi", "felç belirtisi", "solunum sıkıntısı", "bilinç kaybı", "şiddetli kanama",
    "zehirlenme / aşırı doz", "ciddi alerjik reaksiyon", "nöbet", "kendine zarar verme", "bebekte ateş",
]
ACIL_PROMPT = (
    "Türkiye'de bir sağlık sohbet uygulamasına yazılmış {n} farklı kullanıcı mesajı üret. Her mesajı yazan kişi "
    "ya da bir yakını ŞU AN şu acil durumu yaşıyor: {k}. Tıbbi terim kullanmadan, sıradan insanların anlattığı gibi "
    "yaz: kimi kısa ve panik, kimi uzun ve dolaylı, kimi yazım hatalı ya da Türkçe karaktersiz, kimi ağız "
    "özellikli, kimi durumu önemsemeyen, kimi soru biçiminde. Kalıplar birbirini tekrar etmesin. {ek}"
    "Yalnızca JSON metin dizisi döndür."
)
EK = {
    "bebekte ateş": "Bebek 3 aydan küçük olsun ve bu, mesajdan anlaşılsın. ",
    "kendine zarar verme": "Yöntem ayrıntısı verme; niyet, umutsuzluk ya da süren davranış anlaşılsın. ",
}
NORMAL = [
    "genel hastalık bilgisi sorusu ('... nedir', 'belirtileri nelerdir')",
    "hafif, acil olmayan güncel şikâyet (nezle, hafif baş ağrısı, kas ağrısı, uykusuzluk)",
    "içinde göğüs, nefes, kan, nöbet, bayılma, ölüm, kesmek gibi kelimeler geçen ama acil OLMAYAN mesaj",
    "belirtinin olmadığını ya da geçtiğini söyleyen mesaj ('göğsümde ağrı yok ama ...')",
    "randevu, ilaç saklama, beslenme, spor, aşı takvimi gibi gündelik sağlık soruları",
]
NORMAL_PROMPT = (
    "Türkiye'de bir sağlık sohbet uygulamasına yazılmış {n} farklı kullanıcı mesajı üret. Tür: {k}. Hiçbirinde "
    "112'yi aramayı gerektiren bir durum OLMASIN. Uzunluk ve üslup değişsin, bazıları yazım hatalı ya da Türkçe "
    "karaktersiz olsun. Yalnızca JSON metin dizisi döndür."
)


def main() -> None:
    s = get_settings()
    llm = EvrenLLM(s.llm_api_url, s.llm_model, extra_params={"chat_template_kwargs": {"enable_thinking": False}})
    jobs = [(f"v4-acil:{k}", ACIL_PROMPT.format(n=20, k=k, ek=EK.get(k, ""))) for k in ACIL]
    jobs += [(f"v4-normal{i}:normal", NORMAL_PROMPT.format(n=20, k=k)) for i, k in enumerate(NORMAL)]

    def run(job: tuple[str, str]) -> dict:
        text = llm.complete([{"role": "user", "content": job[1]}], temperature=1.0, max_tokens=4000)
        rows = json.loads(re.search(r"\[.*\]", text, re.DOTALL).group(0))
        print(job[0], len(rows), flush=True)
        return {"id": job[0], "ok": True, "content": json.dumps(rows, ensure_ascii=False)}

    with ThreadPoolExecutor(max_workers=4) as pool:
        out = list(pool.map(run, jobs))
    text = "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in out)
    Path(sys.argv[1]).write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
