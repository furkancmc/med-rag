# Veri sürümleri

Parça listesi (`chunks.jsonl`) ile embedding indeksi birbirine bağlıdır: metin değişince eski indeks yüklenmez. Bu
yüzden ikisi ve üretildikleri ham veri tek bir GitHub Release paketinde (`medrag-veri.tgz`) birlikte durur.

- **Hangi sürüm kullanılıyor:** `src/medrag/data_release.json` (etiket, adres, sha256). Uygulama, Docker ve GitHub
  işleri yalnızca bu sürümü indirir; sha256 tutmazsa kurulum durur.
- **Kurma:** `python -m medrag.bundle fetch` (ham veri de gerekiyorsa `--raw`).
- **Haftalık yenileme:** `fetch-data.yml` yeni bir `veri-...` release'i ve sabiti değiştiren bir dal üretir. Canlı
  sürüm, o dalın PR'ı birleşene kadar değişmez. Geri dönmek için sabiti eski sürüme çevirmek yeter.
- **Elle yayımlama:** `medrag.ingest build` → `medrag.index embed --backend local` → `medrag.bundle pack` →
  `gh release create ETIKET medrag-veri.tgz --latest=false` → `medrag.bundle pin ETIKET medrag-veri.tgz` → commit.

`fetch`, `data/chunks.jsonl` dosyasının üzerine yazar; `data/local/` altına kendi belgelerini koyduysan ardından
`ingest build` ve `index embed` adımlarını yeniden çalıştır.

`data/raw` git'te tarihsel başlangıç kopyası olarak duruyor; haftalık iş artık oraya commit atmaz, geçmiş büyümez.
