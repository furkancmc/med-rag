# Barındırma örnekleri

Ortak gereksinimler: `EVREN_API_KEY` ortam değişkeni (sır olarak girin), sunucudan
`https://evren-llmapi.ssyz.org.tr` adresine çıkış erişimi, en az 4 GB bellek (BGE-M3 CPU'da çalışır; ölçülen kullanım ~2,7 GB).

- `render.yaml`: Render (Docker). Sırları panelden girin.
- `fly.toml`: Fly.io (`fly launch --no-deploy`, `fly secrets set EVREN_API_KEY=...`, `fly deploy`).
- `Caddyfile` + `docker-compose.yml`: kendi VPS'inizde otomatik HTTPS.
- `medrag.service`: Docker olmadan systemd ile çalıştırma.

Metrikler (`/api/meta/metrics`) ve geri bildirim özeti yalnızca `MEDRAG_ADMIN_CODE` tanımlıysa, `X-Admin-Code`
başlığıyla açılır.

Ters vekil arkasında `MEDRAG_TRUST_PROXY_HEADERS=1` açın; aksi halde hız sınırı tüm
kullanıcıları vekil IP'si olarak görür. Genel yayında `MEDRAG_ACCESS_CODE` ve `MEDRAG_HSTS=1`
önerilir. Mikrofon ve kamera yalnızca HTTPS'te çalışır.
