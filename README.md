# ns-packages — NopenScript Paket Kataloğu (v1)

Nopen Studio ve Nopen Editor için statik `.nbl` paket kataloğu.

## Nopen Editor Kataloğu Nasıl Okur?

1. **Tek İstekle Katalog Keşfi**:
   - Editor başlangıçta veya paket yöneticisi açıldığında yalnızca `index.json` dosyasını (`schema: 1`) tek bir HTTPS GET isteğiyle okur.
   - Her paket kaydı şu temel alanları içerir: `id`, `name`, `version`, `minOsApi`, `policies`, `repo`, `url`, `sha256`, `protocolStatus`, `summary`, `manifestPath`.
2. **Ayrıntı ve Otomatik Tamamlama**:
   - Kullanıcı bir paketi seçtiğinde Editor, `manifestPath` (ör. `packages/topluyo-bot/0.1.0/manifest.json`) dosyasını okuyarak politika açıklamalarını (`policyDescriptions`) ve dışa aktarılan Nesne/Fiil imzalarını (`exports`) yükler.
3. **Güvenli İndirme ve Doğrulama**:
   - Yalnızca `https://` üzerinden `.nbl` dosyası indirilir.
   - İndirilen `.nbl` dosyasının SHA-256 özeti, `index.json` içindeki 64 karakterlik `sha256` değeriyle birebir eşleşmeden proje dizinine eklenmez.
   - Hedef proje `minOsApi` sürümü ve gerekli `policies` (`POLICY_REQUEST`, ör. `os:ag`) kullanıcı onayına sunulur.

## Yeni `.nbl` Paket Ekleme Kuralı

1. Paket kaynağını saf NopenScript (`.ns`) ile deterministik `.nbl` olarak derleyin ve E2E + ASan/UBSan/LSan testlerinden geçirin.
2. Paket deposunda SemVer etiketi (`vX.Y.Z`) ve GitHub Release yayınlayıp `.nbl` çıktısının SHA-256 özetini hesaplayın.
3. `packages/<paket-id>/<surum>/manifest.json` dosyasını oluşturun:
   - `id`: yalnızca küçük harf, rakam ve tire (`^[a-z0-9]+(?:-[a-z0-9]+)*$`)
   - `version`: katı SemVer (`X.Y.Z`)
   - `url` / `repo`: yalnızca `https://`
   - `sha256`: 64 küçük harfli hex
   - `exports`: `nopen inspect-library` çıktısıyla birebir uyumlu dışa aktarım imzaları
4. `index.json` içine ilgili kaydı ekleyin (`updatedAt` alanını UTC ISO-8601 olarak güncelleyin, tekrarlı `id+version` eklemeyin).
5. Doğrulayıcıyı çalıştırın:

```bash
python3 scripts/validate_registry.py --verify-artifact <paket-id> <yerel-nbl-dosyasi>
```
