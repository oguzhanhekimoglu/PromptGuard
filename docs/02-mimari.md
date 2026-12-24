# PromptGuard — Yazılım Mimari Dokümanı (SAD)

| Alan | Değer |
|---|---|
| Doküman No | PG-SAD-001 |
| Sürüm | 1.2 |
| Hazırlayan | Oğuzhan Hekimoğlu |
| Tarih | 24.12.2026 |
| İlgili doküman | PG-SRS-001 |

## 1. Mimari Hedefler

Mimari kararlar, SRS'teki kalite gereksinimlerinden türetilmiştir:

| Hedef | Kaynak gereksinim | Mimari karşılık |
|---|---|---|
| LLM olmadan test edilebilirlik | K-5, NFR-19..21 | Sağlayıcılar bir **port (arayüz)** arkasında; testlerde `FakeProvider` |
| Genişletilebilirlik | FR-14, FR-23 | Sağlayıcı ve kontrol türleri için **kayıt (registry)** deseni |
| Bakım yapılabilirlik | NFR-22..27 | **Hexagonal (port & adapter)** katmanlı mimari, tek yönlü bağımlılık |
| Güvenilirlik | FR-28, NFR-11..13 | Test durumu başına hata izolasyonu, yeniden deneme politikası |
| Taşınabilirlik | NFR-28..30 | Saf Python, platforma özgü kod yok, `pathlib` kullanımı |

## 2. Katmanlı Yapı

```mermaid
flowchart TB
    subgraph Arayuz["Arayüz katmanı (interfaces)"]
        CLI[cli.py<br/>Typer komutları]
    end
    subgraph Uygulama["Uygulama katmanı (application)"]
        RUN[runner.py<br/>SuiteRunner]
        CMP[comparator.py<br/>Baseline karşılaştırma]
    end
    subgraph Alan["Alan katmanı (domain)"]
        MOD[models.py<br/>Suite, TestCase, Result]
        ASR[assertions/<br/>kontrol türleri + registry]
        PRT[ports.py<br/>LLMProvider, Embedder protokolleri]
    end
    subgraph Altyapi["Altyapı katmanı (infrastructure)"]
        LOAD[config/loader.py<br/>YAML + şema doğrulama]
        OLL[providers/ollama.py]
        OAI[providers/openai_compatible.py]
        CACHE[providers/caching.py<br/>disk önbelleği]
        FAKE[providers/fake.py]
        REP[reporters/<br/>console, html, junit, markdown]
    end

    CLI --> RUN
    CLI --> CMP
    CLI --> LOAD
    CLI --> REP
    RUN --> MOD
    RUN --> ASR
    RUN --> PRT
    CMP --> MOD
    ASR --> PRT
    OLL -.uygular.-> PRT
    OAI -.uygular.-> PRT
    CACHE -.uygular ve sarar.-> PRT
    FAKE -.uygular.-> PRT
    LOAD --> MOD
    REP --> MOD
```

**Bağımlılık kuralı (NFR-27):** Oklar yalnızca içe doğrudur. `domain` paketi `application`, `infrastructure` veya `interfaces` paketlerinden hiçbir şey içe aktaramaz. Bu kural bir mimari testle (`tests/architecture/`) otomatik doğrulanır.

## 3. Paket Yapısı

```
src/promptguard/
├── __init__.py            # sürüm bilgisi, genel API
├── __main__.py            # python -m promptguard
├── cli.py                 # Typer uygulaması (arayüz katmanı)
├── labelling.py           # terminalde insan puanlaması (arayüz katmanı)
├── errors.py              # alan hataları ve çıkış kodu eşlemesi
├── domain/
│   ├── models.py          # suite dosyası: Suite, Case, Variant ve tutarlılık denetimi
│   ├── prompts.py         # modele gönderilenler: şablon, sohbet geçmişi, araçlar
│   ├── results.py         # çalıştırma sonucu: RunResult, CaseResult, AttemptResult
│   ├── agreement.py       # insan-hakem uyumu: ağırlıklı kappa, bootstrap
│   ├── calibration.py     # kalibrasyon dosyası, insan puanları, sonuç
│   ├── statistics.py      # kesin testler, Holm düzeltmesi, Wilson aralığı
│   ├── variations.py      # girdiyi gerçek kullanıcı gibi yeniden yazar (ascii, typos...)
│   ├── ports.py           # LLMProvider, Embedder Protocol tanımları
│   ├── fingerprint.py     # test değişti mi? (girdi ve kontrollerin özeti)
│   ├── templating.py      # Jinja2 StrictUndefined ile şablon çözme
│   └── assertions/
│       ├── base.py        # Assertion arayüzü, AssertionResult, registry
│       ├── text.py        # equals, contains, regex, length...
│       ├── structured.py  # is_json, json_schema
│       ├── performance.py # latency
│       ├── tools.py       # calls_tool (araç çağrısı)
│       ├── semantic.py    # similar (embedding)
│       └── judge.py       # LLM-as-judge
├── application/
│   ├── runner.py          # SuiteRunner: varyant × test × tekrar, eşzamanlılık
│   ├── calibrator.py      # hakemi puanlanmış cevaplarda çalıştırır
│   ├── comparator.py      # baseline karşılaştırma, regresyon tespiti
│   ├── history.py         # çalıştırmaları gruplar, her çifti karşılaştırır
│   ├── planning.py        # kaç tekrar hangi düşüşü kanıtlar?
│   ├── ranking.py         # bir çalıştırmadaki varyantları sıralar
│   ├── robustness.py      # yeniden yazılmış girdileri orijinalleriyle karşılaştırır
│   └── significance.py    # hangi değişiklikler şansla açıklanamaz?
└── infrastructure/
    ├── loader.py          # YAML safe_load + şema doğrulama + hata yolu
    ├── datasets.py        # CSV / JSONL satırlarından test üretir
    ├── files.py           # suite klasörüyle sınırlı dosya okuma
    ├── providers/
    │   ├── http.py        # ortak httpx istemcisi: yeniden deneme, hata çevirisi
    │   ├── ollama.py      # Ollama REST API
    │   ├── openai_compatible.py # OpenAI protokolü (LM Studio, vLLM, bulut)
    │   ├── tools.py       # araç çağrılarının ağ biçimi
    │   ├── caching.py     # sağlayıcıyı saran disk önbelleği
    │   └── fake.py        # deterministik test sağlayıcısı
    └── reporters/
        ├── calibration.py # hakem güvenilirliği tablosu
        ├── console.py     # rich tabloları
        ├── markdown.py    # PR / GitHub iş özeti
        ├── formatting.py  # ortak sayı biçimleri
        ├── html.py        # Jinja2, autoescape açık
        ├── junit.py       # JUnit XML
        └── panel.py       # sonuç paneli (panel.html.j2, panel.css, panel.js)
```

## 4. Temel Akış — `promptguard run`

```mermaid
sequenceDiagram
    actor U as Kullanıcı / CI
    participant C as CLI
    participant L as Loader
    participant R as SuiteRunner
    participant P as LLMProvider
    participant A as Assertion
    participant Rep as Reporters

    U->>C: promptguard run suite.yaml
    C->>L: load(suite.yaml)
    L-->>C: Suite (doğrulanmış) / ConfigError (çıkış 2)
    C->>P: health_check(modeller)
    P-->>C: OK / ProviderUnavailable (çıkış 3)
    C->>R: run(suite)
    loop her varyant × test × tekrar
        R->>P: generate(prompt, options)
        P-->>R: Completion(text, latency, tokens)
        loop her kontrol
            R->>A: evaluate(completion, context)
            A-->>R: AssertionResult(passed, score, reason)
        end
    end
    R-->>C: RunResult
    C->>Rep: yaz(console, json, html, junit)
    C-->>U: çıkış kodu 0 / 1
```

## 5. Tasarım Kararları (ADR Özeti)

| No | Karar | Gerekçe | Alternatif |
|---|---|---|---|
| ADR-01 | Konfigürasyon için Pydantic v2 | Şema doğrulama, hata yolları (FR-02) ve tip güvenliği tek yerde | jsonschema + dataclass |
| ADR-02 | CLI için Typer | Tip ipuçlarından otomatik `--help` (NFR-10), test istemcisi | argparse, click |
| ADR-03 | HTTP için httpx | Senkron/asenkron API, zaman aşımı ve `respx` ile kolay sahteleme | requests |
| ADR-04 | Eşzamanlılık için `ThreadPoolExecutor` | I/O bağımlı iş; basit, test edilebilir | asyncio |
| ADR-05 | Şablonlama için Jinja2 (`StrictUndefined`) | Eksik değişken hatası (FR-07), HTML autoescape (NFR-15) | `str.format` |
| ADR-06 | Kontrol türleri için registry + discriminated union | Yeni tür eklemek tek dosya (FR-23), açık/kapalı prensibi | if/else zinciri |
| ADR-07 | Paket yönetimi için uv | Hızlı, kilit dosyası ile tekrarlanabilir kurulum | pip + requirements.txt |
| ADR-08 | `src/` düzeni | Testlerin kurulu paketi test etmesini garanti eder | düz düzen |
| ADR-09 | Önbellek, sağlayıcıyı saran bir **decorator** | Runner ve sağlayıcılar önbelleği bilmez; anahtar deneme numarasını da içerdiği için `repeat` bağımsız örneklemeyi korur | Runner içinde önbellek |
| ADR-10 | Ortak `JsonHttpClient` (kalıtım yerine kompozisyon) | Yeniden deneme mantığı tek yerde (DRY), her sağlayıcı yalnızca kendi protokolünü bilir | Ortak temel sınıf |
| ADR-11 | API anahtarı yalnızca ortam değişkeninden, suite'te sadece değişkenin adı | Anahtarın depoya sızmasını tasarımla engeller (NFR-31) | YAML içinde anahtar |
| ADR-12 | Regresyon kararı için kesin testler (Fisher, işaret değiştirme) ve Holm düzeltmesi, yalnız standart kütüphaneyle | Küçük örneklemde doğru, deterministik (NFR-02), ağır bağımlılık yok; ayrıntı: [06-istatistik.md](06-istatistik.md) | SciPy, normal yaklaşım, bootstrap |
| ADR-13 | Panel, sunucu yerine **tek dosyalık statik HTML** | Açık port ve saldırı yüzeyi yok, kurulum gerektirmez; CI çıktısı olarak eklenebilir veya statik barındırılabilir. İstatistikler Python'da hesaplanır, betik yalnızca gösterir | Yerel web sunucusu, ön yüz çatısı |
| ADR-14 | Tablolar (CSV/JSONL) yükleme sırasında sıradan testlere açılır | Runner, raporlar ve istatistik tablodan habersizdir; tablo içeriği yalnızca bir kez, veri olarak yerleştirilir | Çalışma anında satır döngüsü |
| ADR-15 | Araç çağrıları doğrulanır ama **çalıştırılmaz** | Testin yan etkisi olmaz, güvenli ve tekrarlanabilir kalır; aracın kendisi uygulamanın birim testlerinin konusudur | Suite içinde kod çalıştırma |

## 6. Uygulanan Tasarım Prensipleri

- **SOLID:** Her kontrol tek sorumluluğa sahiptir (SRP); yeni kontrol eklemek mevcut kodu değiştirmez (OCP); runner somut sağlayıcıya değil `LLMProvider` protokolüne bağımlıdır (DIP).
- **Bağımlılık enjeksiyonu:** `SuiteRunner` sağlayıcı ve embedder nesnelerini dışarıdan alır; testlerde sahteleri verilir.
- **Saf çekirdek:** Kontroller yan etkisizdir; aynı girdi → aynı sonuç (NFR-02), bu da özellik tabanlı testi mümkün kılar.
- **Hata sınıflandırması:** Kullanıcı hataları (`ConfigError`), ortam hataları (`ProviderUnavailableError`) ve hata/bug'lar ayrıştırılır; her biri bir çıkış koduna eşlenir (FR-37).
