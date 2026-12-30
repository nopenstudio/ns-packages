# ns-packages — NopenScript Paket Kataloğu (`schema: 1`)

**Nopen Studio** ve **Nopen Editor** (`Kütüphaneler` sekmesi) için statik, SHA-256 doğrulamalı `.nbl` kütüphane kataloğu.

> **Kodlama Anayasası:** Tüm paket manifestleri, `exports` adları ve parametre adları [AGENTS.md](AGENTS.md) içindeki **NopenScript Dil ve İsimlendirme Anayasası**'na (boşluklu doğal Türkçe, eksiksiz Türkçe karakter, alt çizgisiz yüzey, küçük harfli gömülü operatör kanunu) uymak zorundadır. CI üzerinde hem `scripts/validate_registry.py` hem `scripts/ns-style-check.py` çalıştırılır.

## Yayınlanan Paketler

| Paket ID | Ad | Sürüm | En Az NopenOS API | Politika | Durum |
| --- | --- | --- | --- | --- | --- |
| `topluyo-bot` | Topluyo Bot SDK | `0.3.0` | `3.5` | `os:ag` | `LIVE_VERIFIED` |
| `topluyo-bot` | Topluyo Bot SDK | `2.0.0` | `3.5` | `os:ag` | `LIVE_VERIFIED` |

Nopen Editor 0.4.x, [index.json](index.json) üzerinden 0.3.0 paketini görür. NopenScript v2 ve şablon kitaplıkları için [index-v2.json](index-v2.json) kullanılır. Bot kodunu taşırken [Topluyo SDK kılavuzundaki](https://github.com/nopenstudio/topluyo-ns) `kat "topluyo".` ve `Bot` örneğini izleyin.

## Nopen Editor Kataloğu Nasıl Okur?

1. **Tek İstekle Katalog Keşfi:**
   - Editor başlangıçta veya `Kütüphaneler` sekmesi açıldığında `index.json` (`schema: 1`) dosyasını tek bir HTTPS GET isteğiyle okur (çevrimdışı yerel önbellekli).
   - Temel alanlar: `id`, `name`, `version`, `minOsApi`, `policies`, `repo`, `url`, `sha256`, `protocolStatus`, `summary`, `manifestPath`.
2. **Ayrıntı ve Dinamik Kod Tamamlama:**
   - NopenScript v2 desteği olan Editor, `packages/topluyo-bot/2.0.0/manifest.json` kaydından politika açıklamalarını, fiil imzalarını ve `Bot`, `Komut`, `Zamanlayıcı`, `Duyuru` şablonlarını okuyup kod tamamlamasında gösterir.
3. **Güvenli İndirme ve SHA-256 Doğrulama:**
   - Yalnızca `https://` URL kabul edilir.
   - İndirilen `.nbl` dosyasının SHA-256 özeti `index.json` içindeki 64 karakterlik hex özetle birebir eşleşmeden diske yazılmaz.
   - Doğrulanan paket projenin `libs/<id>.nbl` yoluna (path traversal korumalı) kaydedilir ve `nopen.project.json` içine `"dependencies"` + gerekli politika (`os:ag`) eklenir.

## Yeni `.nbl` Paket Ekleme veya Güncelleme Kuralı

1. Paket kaynağını saf NopenScript (`.ns`) ile deterministik `.nbl` olarak derleyin ve E2E + ASan/UBSan/LSan + `ns-style-check.py` kapılarından geçirin.
2. **Önce** paket deposunda SemVer etiketli (`vX.Y.Z`) GitHub Release yayınlayın ve `.nbl` dosyasının yayında olduğunu (HTTP 200) doğrulayın.
3. `packages/<paket-id>/<sürüm>/manifest.json` dosyasını oluşturun (`id`: `^[a-z0-9]+(?:-[a-z0-9]+)*$`, `version`: katı SemVer `X.Y.Z`, `url`/`repo`: yalnızca `https://`, `sha256`: 64 küçük harfli hex, `exports`: boşluklu doğal Türkçe).
4. `index.json` kaydını güncelleyin (`updatedAt` UTC ISO-8601) ve dizinlenmemiş yetim manifest bırakmayın.
5. Tüm doğrulayıcıları çalıştırın:

```bash
python3 scripts/ns-style-check.py --self-test
python3 scripts/ns-style-check.py
python3 scripts/validate_registry.py --index index-v2.json --verify-artifact <paket-id> <yerel-nbl-dosyası>
```

## Lisans

NopenScript paket kataloğu ve Nopen Studio’nun bu katalog için ürettiği paketler [MIT](LICENSE) ile lisanslanır. Katalogdaki Topluyo Bot SDK paketi de [MIT lisanslı SDK kaynağından](https://github.com/nopenstudio/topluyo-ns/blob/main/LICENSE) üretilir. Kataloğa paket eklerken paketin kendi lisans ve telif bildirimlerini dağıtımla birlikte koruyun.
