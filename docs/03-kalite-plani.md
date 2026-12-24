# PromptGuard — Yazılım Kalite Güvence Planı (SQAP)

| Alan | Değer |
|---|---|
| Doküman No | PG-SQAP-001 |
| Sürüm | 1.1 |
| Hazırlayan | Oğuzhan Hekimoğlu |
| Tarih | 18.12.2026 |
| Dayandığı standart | IEEE 730-2014, ISO/IEC 25010:2023 |

## 1. Amaç

Bu plan, PromptGuard projesinde kalitenin **nasıl tanımlanacağını, ölçüleceğini ve güvence altına alınacağını** belirler. Kalite hedefleri SRS'teki fonksiyonel olmayan gereksinimlerden (NFR) alınmıştır ve her biri otomatik bir araçla ölçülür.

## 2. Kalite Modeli ve Metrikler

ISO/IEC 25010:2023 karakteristiklerinin projeye uyarlanması:

| Karakteristik | Alt karakteristik | Metrik | Hedef | Araç | Ölçüm sıklığı |
|---|---|---|---|---|---|
| Fonksiyonel uygunluk | Fonksiyonel tamlık | M gereksinimlerinin test kapsamı | %100 | İzlenebilirlik matrisi | Her sürüm |
| Fonksiyonel uygunluk | Fonksiyonel doğruluk | Başarısız test sayısı | 0 | pytest | Her commit |
| Performans verimliliği | Zaman davranışı | Test durumu başına ek yük | < 20 ms | pytest-benchmark | Her sürüm |
| Uyumluluk | Birlikte çalışabilirlik | JUnit XML şema uygunluğu | Geçerli | xmlschema testi | Her commit |
| Etkileşim yeteneği | Kullanıcı hata koruması | Yığın izi sızdıran hata mesajı | 0 | CLI testleri | Her commit |
| Güvenilirlik | Hata toleransı | Hata enjeksiyonu testlerinin geçmesi | %100 | pytest | Her commit |
| Güvenlik | Bütünlük | Bandit orta/yüksek bulgu | 0 | bandit | Her commit |
| Güvenlik | Bütünlük | Bilinen zafiyetli bağımlılık | 0 | pip-audit | Her commit |
| Bakım yapılabilirlik | Test edilebilirlik | Satır / dal kapsamı | ≥ %85 / ≥ %80 | pytest-cov | Her commit |
| Bakım yapılabilirlik | Test edilebilirlik | Mutasyon skoru (çekirdek) | ≥ %70 | mutmut | Haftalık / sürüm |
| Bakım yapılabilirlik | Analiz edilebilirlik | Çevrimsel karmaşıklık | ≤ 10 / fonksiyon | radon, ruff C901 | Her commit |
| Bakım yapılabilirlik | Değiştirilebilirlik | Bakım yapılabilirlik indeksi | A | radon mi | Her sürüm |
| Bakım yapılabilirlik | Modülerlik | Katman ihlali | 0 | mimari test | Her commit |
| Bakım yapılabilirlik | Analiz edilebilirlik | Tip hatası / lint ihlali | 0 / 0 | mypy --strict, ruff | Her commit |
| Esneklik | Kurulabilirlik | Desteklenen OS / Python | 3 / 3 | CI matrisi | Her commit |

## 3. Test Stratejisi

### 3.1 Test Seviyeleri

| Seviye | Kapsam | LLM gerekir mi? | Konum | CI'da |
|---|---|---|---|---|
| Birim (unit) | Kontroller, şablonlama, modeller, karşılaştırıcı | Hayır (sahte) | `tests/unit/` | Her commit |
| Özellik tabanlı (property-based) | Kontrollerin değişmezleri (ör. `contains(x, x)` her zaman geçer) | Hayır | `tests/unit/` | Her commit |
| Entegrasyon | Loader + runner + reporter birlikte; Ollama HTTP sahtesi (`respx`) | Hayır | `tests/integration/` | Her commit |
| Uçtan uca (E2E) | CLI komutları gerçek dosyalarla; çıkış kodları | Hayır (FakeProvider) | `tests/e2e/` | Her commit |
| Canlı (live) | Gerçek Ollama ile duman testi | **Evet** | `tests/live/` (`-m live`) | Elle / zamanlanmış |
| Mimari | Katman bağımlılık kuralları | Hayır | `tests/architecture/` | Her commit |
| Performans | NFR-03..05 | Hayır | `tests/performance/` | Sürüm öncesi |
| Güvenlik | XSS, prompt injection, safe_load | Hayır | `tests/security/` | Her commit |
| Mutasyon | Test takımının gücü | Hayır | mutmut (Linux/Docker) | Haftalık |

### 3.2 Test Tasarım Teknikleri

- **Denklik sınıfları ve sınır değer analizi:** Eşik değerli kontroller (`min_length`, `latency`, `similar`, `judge.min_score`) için eşik −1, eşik, eşik +1 durumları.
- **Karar tablosu:** `repeat` × `pass_threshold` kombinasyonlarının durum sonucuna etkisi.
- **Durum geçişi:** Bir test durumunun `pending → running → passed/failed/error` geçişleri.
- **Hata tahmini:** Boş çıktı, Unicode/Türkçe karakter (`İ/ı` büyük-küçük harf), çok uzun çıktı, kod bloğu içinde JSON.
- **Özellik tabanlı test:** Hypothesis ile rastgele girdiler.

### 3.3 Giriş/Çıkış Kriterleri

- **Bir PR'ın birleştirilebilmesi için:** Tüm CI işleri yeşil, kapsam eşiği sağlanmış, PR şablonundaki kontrol listesi tamamlanmış. İnsan incelemesi otomatik kalite kapılarıyla birlikte uygulanır.
- **Sürüm çıkarılabilmesi için:** Tüm M gereksinimleri izlenebilirlik matrisinde test edilmiş, mutasyon skoru hedefte, CHANGELOG güncel, canlı duman testi geçmiş.

## 4. Statik Analiz ve Kod Standartları

| Araç | Amaç | Yapılandırma |
|---|---|---|
| ruff (lint) | PEP 8, hata kalıpları, import düzeni, docstring, karmaşıklık | `pyproject.toml` → `[tool.ruff]` |
| ruff (format) | Tutarlı biçimlendirme | Satır uzunluğu 100 |
| mypy | Statik tip denetimi | `strict = true` |
| bandit | Güvenlik açıkları | `pyproject.toml` → `[tool.bandit]` |
| radon | Karmaşıklık ve bakım indeksi | CI raporu |
| pip-audit | Bağımlılık zafiyetleri | CI |
| CodeQL | Kod ve iş akışlarında veri akışı temelli güvenlik analizi | `.github/workflows/codeql.yml` |
| pre-commit | Yukarıdakilerin commit öncesi yerelde çalışması | `.pre-commit-config.yaml` |

## 5. Yapılandırma Yönetimi ve Süreç

- **Sürüm kontrolü:** Git, GitHub (public depo).
- **Dal stratejisi:** Değişiklikler küçük ve tek amaçlı commit'ler halinde `main` dalına gönderilir. Her commit önce yerelde pre-commit kapılarından, ardından CI'daki tüm kalite kapılarından geçer. Dış katkılar için GitHub Flow (`feat/…`, `fix/…` dalları + PR) kullanılır.
- **Commit standardı:** [Conventional Commits](https://www.conventionalcommits.org/) (`feat:`, `fix:`, `test:`, `docs:`, `refactor:`, `ci:`, `chore:`).
- **Sürümleme:** Anlamsal sürümleme (SemVer); değişiklikler `CHANGELOG.md` (Keep a Changelog formatı).
- **Tekrarlanabilir ortam:** `uv.lock` kilit dosyası, Docker imajı.
- **Hata yönetimi:** GitHub Issues — hata şablonu (önem derecesi, tekrar adımları, beklenen/gerçekleşen), etiketler (`bug`, `severity:high` vb.).
- **Kod inceleme:** Otomatik kalite kapıları ve PR şablonu kontrol listesi: test eklendi mi, dokümantasyon güncellendi mi, ilgili gereksinim ID'si belirtildi mi.

## 6. Sürekli Entegrasyon (CI) Kalite Kapıları

```mermaid
flowchart LR
    P[Push / PR] --> L[lint<br/>ruff + format]
    P --> T[typecheck<br/>mypy --strict]
    P --> S[security<br/>bandit + pip-audit]
    P --> Q[CodeQL<br/>veri akışı analizi]
    P --> A[action<br/>kendi Action'ını çalıştırır]
    P --> U[test matrisi<br/>3 OS, 3 Python (7 iş)<br/>coverage ≥ %85]
    L & T & S & Q & A & U --> G{Hepsi yeşil?}
    G -->|Evet| M[Birleştirilebilir]
    G -->|Hayır| X[Engellendi]
```

## 7. İzlenebilirlik Matrisi

Her test, `@pytest.mark.req("FR-xx")` işaretiyle doğruladığı gereksinime bağlanır. Matris bu işaretlerden **otomatik üretilir** ve [`04-izlenebilirlik-matrisi.md`](04-izlenebilirlik-matrisi.md) dosyasında tutulur:

```console
uv run pytest --collect-only -q -m "live or not live" --traceability docs/04-izlenebilirlik-matrisi.md
```

CI'daki `traceability` işi matrisi yeniden üretir ve depodaki sürümle farklıysa başarısız olur; böylece doküman koddan geri kalamaz. Test fonksiyonu yerine bir araçla doğrulanan gereksinimler (ör. NFR-24 → mypy) matriste "araç" olarak, bilinçli olarak ertelenen **Could** gereksinimleri "ertelendi" olarak gösterilir.

## 8. Riskler

| Risk | Olasılık | Etki | Önlem |
|---|---|---|---|
| LLM çıktılarının deterministik olmaması testleri kararsız (flaky) yapar | Yüksek | Yüksek | Birim/entegrasyon testlerinde sahte sağlayıcı; canlı testlerde `temperature: 0`, `seed`, `repeat` + `pass_threshold` |
| CI ortamında Ollama/model bulunmaması | Yüksek | Orta | Canlı testler ayrı işaretli (`-m live`) ve isteğe bağlı |
| LLM-as-judge'ın kendisinin hatalı puanlaması | Orta | Orta | Hakem prompt'ları PromptGuard ile test edilir (dogfooding), kalibrasyon seti |
| mutmut'un Windows'ta çalışmaması | Yüksek | Düşük | Mutasyon testi Linux CI (`mutation.yml`) ve Docker üzerinde çalıştırılır |
| Kapsam kayması | Orta | Orta | MoSCoW önceliklendirme; önce M gereksinimleri |
