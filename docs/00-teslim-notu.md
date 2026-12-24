# Yazılım Kalitesi Dersi — Proje Teslim Notu

| | |
|---|---|
| Proje | **PromptGuard** — LLM prompt'ları için regresyon testi aracı |
| Hazırlayan | Oğuzhan Hekimoğlu |
| Teslim tarihi | 18.12.2026 |
| Kaynak kod | https://github.com/oguzhanhekimoglu/PromptGuard |
| Sürüm | 0.2.0 |

## Proje ne yapıyor?

LLM tabanlı uygulamalarda bir prompt'u değiştirmek ya da daha küçük bir modele geçmek, kaliteyi fark edilmeden düşürebilir. LLM çıktıları deterministik olmadığı için bu durum klasik birim testleriyle yakalanamaz. PromptGuard, test senaryolarını YAML ile tanımlamayı, bunları Ollama veya OpenAI uyumlu sunuculardaki modellerde **tekrarlı** olarak çalıştırmayı ve çıktıları 13 farklı kontrolle değerlendirmeyi sağlar. Kontroller arasında JSON şema doğrulaması, anlamsal benzerlik ve LLM hakemi bulunur. Sonuçlar önceki bir çalıştırmayla karşılaştırılır; kalite düşüşü olduğunda CI başarısız olur.

## Dokümanlar (okuma sırası)

| # | Doküman | İçerik |
|---|---|---|
| 1 | [01-SRS.md](01-SRS.md) | Gereksinimler (ISO/IEC/IEEE 29148): 61 fonksiyonel, 33 fonksiyonel olmayan gereksinim, kullanım senaryoları, kabul kriterleri |
| 2 | [02-mimari.md](02-mimari.md) | Katmanlı (hexagonal) mimari, sıralı diyagram, tasarım kararları |
| 3 | [03-kalite-plani.md](03-kalite-plani.md) | Kalite güvence planı (IEEE 730, ISO/IEC 25010): metrikler, test stratejisi, CI kalite kapıları, riskler |
| 4 | [04-izlenebilirlik-matrisi.md](04-izlenebilirlik-matrisi.md) | Gereksinim → test izlenebilirliği (testlerden otomatik üretilir) |
| 5 | [05-kalite-raporu.md](05-kalite-raporu.md) | **Ölçülen tüm metrikler ve hedeflerle karşılaştırması** |
| 6 | [06-istatistik.md](06-istatistik.md) | İstatistiksel regresyon kararı: yöntem, simülasyon ve gerçek model deneyi |
| 7 | [07-benzer-araclar.md](07-benzer-araclar.md) | promptfoo, garak, PyRIT ve diğer araçlarla karşılaştırma |
| 8 | [08-hakem-guvenilirligi.md](08-hakem-guvenilirligi.md) | Hakem modelin insan puanlarıyla uyumu nasıl ölçülür |
| 9 | [09-turkce-deney.md](09-turkce-deney.md) | Yedi yerel modelin Türkçe görevlerdeki başarısı |
| 10 | [10-prompt-injection-deneyi.md](10-prompt-injection-deneyi.md) | Prompt'a yazılan bir sır 16 saldırıya karşı ne kadar korunabiliyor |
| — | [how-it-works.md](how-it-works.md) | Yöntemin ve tasarımın İngilizce özeti |
| — | [reference.md](reference.md) | Kullanım başvurusu (İngilizce) |
| — | [demo/](demo/index.html) | Gerçek modellerle hazırlanmış örnek sonuç paneli |
| — | [kanitlar/](kanitlar/) | Gerçek model karşılaştırmasının HTML raporu ve JSON sonucu, offline demo raporu |

## Kalite özeti

| Metrik | Hedef | Sonuç |
|---|---|---|
| Otomatik test | — | 645 |
| Kod kapsamı (satır + dal) | ≥ %85 | %99,7 |
| Mutasyon skoru | ≥ %70 | %95,0 |
| Gereksinim kapsamı | Tüm *Must* gereksinimleri | 94 gereksinimin tamamı |
| Çevrimsel karmaşıklık | ≤ 10 | En yüksek 10, ortalama 3,0 |
| mypy strict / ruff / bandit / bağımlılık zafiyeti | 0 | 0 |
| Platform | 3 işletim sistemi, 3 Python sürümü | CI'da 7 kombinasyon |

## Çalıştırma

Gereksinimler: Python ≥ 3.11 ve [uv](https://docs.astral.sh/uv/). Ollama **gerekmez**: aşağıdaki ilk iki komut model olmadan çalışır.

```console
uv sync                                   # bağımlılıkları kurar
uv run pytest                             # 634 testi çalıştırır, kapsam raporu verir

uv run promptguard run examples/offline-demo/promptguard.yaml --html rapor.html
```

Ollama kuruluysa gerçek modellerle karşılaştırma:

```console
ollama pull llama3.1:8b && ollama pull llama3.2:1b && ollama pull bge-m3
uv run promptguard run examples/support-tickets/promptguard.yaml --html rapor.html
```

Diğer kalite kontrolleri:

```console
uv run ruff check .                       # lint
uv run mypy                               # statik tip denetimi (strict)
uv run bandit -c pyproject.toml -r src    # güvenlik taraması
uv run radon cc src -s -a                 # karmaşıklık
uv run pytest -m live                     # gerçek Ollama ile duman testleri
```

## Klasör yapısı

```
src/promptguard/     kaynak kod (domain / application / infrastructure / cli)
tests/               unit, integration, e2e, security, architecture, performance, live testleri
examples/            offline demo ve gerçek model karşılaştırma suite'leri
docs/                ders dokümanları ve kanıtlar
.github/workflows/   CI (lint, tip, güvenlik, test matrisi, paket/Docker) ve mutasyon testi
```
