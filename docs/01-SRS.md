# PromptGuard — Yazılım Gereksinimleri Spesifikasyonu (SRS)

| Alan | Değer |
|---|---|
| Doküman No | PG-SRS-001 |
| Sürüm | 1.5 |
| Hazırlayan | Oğuzhan Hekimoğlu |
| Tarih | 18.12.2026 |
| Ders | Yazılım Kalitesi |
| Dayandığı standartlar | ISO/IEC/IEEE 29148:2018 (gereksinim mühendisliği), ISO/IEC 25010:2023 (ürün kalite modeli) |
| Durum | Onaya sunuldu |

### Sürüm Geçmişi

| Sürüm | Tarih | Değişiklik | Hazırlayan |
|---|---|---|---|
| 0.1 | 18.12.2026 | İlk taslak | Oğuzhan Hekimoğlu |
| 1.5 | 25.12.2026 | FR-56..FR-62 (tablodan test, sohbet geçmişi, araç çağrısı, tekrar planlama, kalanları yeniden çalıştırma, değişen testi ayırma, hatalı denemeleri karara katmama) eklendi | Oğuzhan Hekimoğlu |
| 1.4 | 24.12.2026 | FR-50..FR-55 ve NFR-33 (çalıştırma geçmişi, sonuç paneli, sıralama, dayanıklılık testi, hakem token'ları) eklendi | Oğuzhan Hekimoğlu |
| 1.3 | 24.12.2026 | FR-47..FR-49 (hakem güvenilirliği) eklendi | Oğuzhan Hekimoğlu |
| 1.2 | 24.12.2026 | FR-44..FR-46 (istatistiksel regresyon kararı) eklendi | Oğuzhan Hekimoğlu |
| 1.1 | 24.12.2026 | FR-39..FR-43, NFR-31 ve NFR-32 eklendi; FR-09 ve FR-29 gerçekleştirildi | Oğuzhan Hekimoğlu |
| 1.0 | 18.12.2026 | NFR-08 otomatik doğrulanabilir hale getirildi, çıkış kodları 4 ve 130 eklendi | Oğuzhan Hekimoğlu |

---

## 1. Giriş

### 1.1 Amaç

Bu doküman, büyük dil modeli (LLM) tabanlı uygulamaların prompt ve model değişikliklerine karşı **otomatik regresyon testi** yapılmasını sağlayan **PromptGuard** aracının yazılım gereksinimlerini tanımlar. Doküman; geliştirici, ders sorumlusu ve aracı kullanacak geliştiriciler için tek doğruluk kaynağıdır. Her gereksinim benzersiz bir kimlik taşır ve test durumlarıyla izlenebilirlik matrisi (bkz. `docs/03-kalite-plani.md`) üzerinden ilişkilendirilir.

### 1.2 Problem Tanımı

Klasik yazılımda aynı girdi aynı çıktıyı üretir ve birim testleri `assert sonuc == beklenen` ile yazılabilir. LLM tabanlı uygulamalarda ise:

1. Çıktılar **deterministik değildir**; aynı prompt farklı çalıştırmalarda farklı metin üretebilir.
2. Prompt metnindeki küçük bir değişiklik veya model sürümü değişikliği (ör. `llama3.1:8b` → `llama3.2:1b`) kaliteyi **sessizce** düşürebilir.
3. Doğruluk çoğu zaman tam eşitlikle değil; **anlamsal benzerlik, yapısal geçerlilik (JSON) veya bir rubriğe uygunluk** ile ölçülebilir.

Sonuç olarak ekipler LLM davranışını elle, tekrarlanamaz biçimde test etmekte ve kalite gerilemelerini üretimde fark etmektedir.

### 1.3 Kapsam

PromptGuard, yerel olarak (Ollama üzerinden) çalışan LLM'ler için:

- Test senaryolarını **bildirimsel YAML** dosyalarıyla tanımlamayı,
- Bu senaryoları bir veya birden çok model/prompt varyantı üzerinde çalıştırmayı,
- Çıktıları deterministik, yapısal, anlamsal ve LLM-hakem (LLM-as-judge) kontrolleriyle değerlendirmeyi,
- Sonuçları bir **referans (baseline)** çalıştırmayla karşılaştırıp regresyonları tespit etmeyi,
- Terminal, HTML ve JUnit XML raporları üretmeyi ve CI süreçlerine entegre olmayı

sağlayan bir **komut satırı aracı (CLI) ve Python kütüphanesidir**.

**Kapsam dışı:** Model eğitimi/ince ayarı, bulut LLM sağlayıcılarının (OpenAI vb.) ilk sürümde desteklenmesi, grafik masaüstü arayüzü, çok kullanıcılı sunucu modu.

### 1.4 Tanımlar ve Kısaltmalar

| Terim | Açıklama |
|---|---|
| LLM | Large Language Model — büyük dil modeli |
| Ollama | LLM'leri yerelde çalıştıran ve HTTP API sunan araç |
| Suite (test takımı) | Bir YAML dosyasında tanımlanan sağlayıcı, prompt ve test durumları bütünü |
| Test durumu (case) | Bir prompt'a verilen girdi değişkenleri ve beklenen çıktı kontrolleri |
| Kontrol (assertion) | Model çıktısına uygulanan, geçti/kaldı ve isteğe bağlı skor üreten kural |
| Sağlayıcı (provider) | LLM'e istek gönderen bileşen (ör. Ollama) |
| Varyant | Aynı testlerin çalıştırıldığı model × prompt kombinasyonu |
| Baseline | Karşılaştırma için referans alınan önceki çalıştırma sonucu |
| Regresyon | Baseline'a göre geçme oranında tolerans üstü düşüş |
| LLM-as-judge | Bir çıktının kalitesini rubriğe göre ikinci bir LLM'e puanlatma yöntemi |
| Geçme oranı (pass rate) | Tekrarlı çalıştırmalarda başarılı çalıştırma sayısı / toplam çalıştırma |
| CI | Continuous Integration — sürekli entegrasyon |

### 1.5 Referanslar

- ISO/IEC/IEEE 29148:2018 — Systems and software engineering — Requirements engineering
- ISO/IEC 25010:2023 — Product quality model
- IEEE 730-2014 — Software Quality Assurance Processes
- Ollama REST API dokümantasyonu
- JUnit XML rapor formatı (CI araçlarının ortak test raporu formatı)

---

## 2. Genel Tanım

### 2.1 Ürün Perspektifi

PromptGuard bağımsız bir CLI aracıdır ve aynı zamanda Python kütüphanesi olarak içe aktarılabilir. Dış sistemlerle ilişkisi:

```mermaid
flowchart LR
    Dev[Geliştirici] -->|YAML suite| PG[PromptGuard CLI]
    CI[CI sunucusu<br/>GitHub Actions] -->|promptguard run| PG
    PG -->|HTTP /api/chat, /api/embed| OL[Ollama sunucusu]
    PG -->|JSON sonuç| FS[(Dosya sistemi)]
    PG -->|HTML / JUnit XML| FS
    FS -->|baseline.json| PG
```

### 2.2 Kullanıcı Sınıfları

| Kullanıcı | Özellik | Beklenti |
|---|---|---|
| LLM uygulama geliştiricisi | Python ve YAML bilir | Prompt değiştirdiğinde hızlı geri bildirim |
| QA / test mühendisi | Test kavramlarını bilir, LLM uzmanı olmayabilir | Kod yazmadan test tanımlama, okunaklı rapor |
| CI sistemi | İnsan değil | Anlamlı çıkış kodları, makinece okunur rapor |

### 2.3 Ürün Fonksiyonlarının Özeti

1. YAML suite tanımlama ve doğrulama
2. Prompt şablonlama ve Ollama üzerinden çalıştırma
3. Çok çeşitli kontrol türleriyle çıktı değerlendirme
4. Tekrarlı ve çok varyantlı (matris) çalıştırma
5. Sonuçların kaydedilmesi ve baseline ile regresyon karşılaştırması
6. Terminal, HTML ve JUnit XML raporlama

### 2.4 Kısıtlar

- **K-1:** Python ≥ 3.11 ile geliştirilecektir.
- **K-2:** Birincil LLM sağlayıcısı Ollama'dır; OpenAI uyumlu sunucular ikinci sağlayıcı olarak desteklenir ve mimari yenilerini eklemeye açıktır.
- **K-3:** Araç internet bağlantısı gerektirmemelidir (yerel Ollama yeterlidir).
- **K-4:** Kaynak kodu MIT lisansıyla açık kaynak olarak GitHub'da yayınlanacaktır.
- **K-5:** Birim testleri gerçek bir LLM'e ihtiyaç duymadan çalışabilmelidir.

### 2.5 Varsayımlar ve Bağımlılıklar

- **V-1:** Kullanıcının makinesinde Ollama kurulu ve test edilecek modeller indirilmiş durumdadır.
- **V-2:** Anlamsal benzerlik için bir embedding modeli (varsayılan `bge-m3`) mevcuttur.
- **V-3:** LLM-as-judge için kullanılacak hakem modeli, test edilen modelden ayrı tanımlanabilir.

---

## 3. Fonksiyonel Gereksinimler

Öncelikler **MoSCoW** yöntemiyle verilmiştir: **M** (Must — zorunlu), **S** (Should — olmalı), **C** (Could — olabilir).

### 3.1 Suite Tanımı ve Doğrulama

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-01 | Sistem, sağlayıcı ayarlarını, prompt şablonlarını, varsayılanları ve test durumlarını içeren bir YAML suite dosyasını okuyabilmelidir. | M |
| FR-02 | Sistem, suite dosyasını çalıştırmadan önce bir şemaya göre doğrulamalı; geçersiz dosyada hatalı alanın yolunu (ör. `tests[2].assert[0].type`) ve hatanın nedenini bildirmelidir. | M |
| FR-03 | `promptguard validate <dosya>` komutu, LLM çağırmadan yalnızca doğrulama yapmalıdır. | M |
| FR-04 | Suite içindeki varsayılan değerler (`defaults`), test durumu düzeyinde ezilebilmelidir. | S |
| FR-05 | Test durumları etiketlenebilmeli (`tags`) ve `--tag` / `--filter` ile alt küme seçilerek çalıştırılabilmelidir. | S |
| FR-56 | Bir test, bir CSV veya JSONL tablosunun **her satırı** için ayrı bir teste dönüştürülebilmeli (`data`); sütunlar değişken olmalı, hatalar tablo satırını göstermeli, tablo içeriği şablon olarak yorumlanmamalıdır. | S |

**Kabul kriteri (FR-02):**
- *Verilen* `tests[0].assert[0].type` alanı `contans` (yazım hatası) olan bir suite,
- *Ne zaman* `promptguard validate` çalıştırılırsa,
- *O zaman* çıkış kodu `2` olmalı ve mesaj hatalı alan yolunu ile geçerli kontrol türlerini içermelidir.

### 3.2 Prompt Şablonlama

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-06 | Prompt'lar değişken içeren şablonlar olarak tanımlanabilmeli; test durumundaki `vars` değerleri şablona yerleştirilmelidir. | M |
| FR-07 | Şablonda kullanılan ancak test durumunda tanımlanmamış bir değişken, model çağrılmadan önce hata olarak raporlanmalıdır. | M |
| FR-08 | Prompt'lar sistem mesajı ve kullanıcı mesajı olarak ayrı tanımlanabilmelidir. | S |
| FR-09 | Prompt şablonu harici bir dosyadan (`file: prompts/x.txt`) okunabilmelidir. | C |
| FR-57 | Test, sorudan önceki **sohbet geçmişini** içerebilmelidir (`history`). Cevabı yazılmamış mesajları test edilen model yanıtlamalıdır. | S |

### 3.3 LLM Sağlayıcısı

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-10 | Sistem, Ollama HTTP API'si üzerinden belirtilen modele istek gönderip yanıt metnini, gecikme süresini ve token sayılarını almalıdır. | M |
| FR-11 | Model parametreleri (`temperature`, `seed`, `top_p`, `num_predict`) suite'ten yapılandırılabilmelidir. | M |
| FR-12 | Geçici hatalarda (bağlantı hatası, HTTP 5xx, zaman aşımı) üstel bekleme ile yapılandırılabilir sayıda yeniden deneme yapılmalıdır (varsayılan 3). | M |
| FR-13 | Ollama sunucusuna ulaşılamıyorsa veya model yüklü değilse, testler başlamadan önce anlaşılır bir hata mesajı verilmelidir. | M |
| FR-14 | Sağlayıcılar ortak bir arayüzü uygulamalı; yeni bir sağlayıcı mevcut kodu değiştirmeden eklenebilmelidir. | M |
| FR-39 | Sistem, OpenAI sohbet protokolünü konuşan sunucuları (LM Studio, vLLM, llama.cpp, bulut API'leri) `provider.type: openai` ile kullanabilmelidir. | S |

### 3.4 Kontroller (Assertions)

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-15 | **Metin kontrolleri:** `equals`, `contains`, `icontains` (büyük/küçük harf duyarsız), `not_contains`, `starts_with`, `regex`. | M |
| FR-16 | **Uzunluk kontrolleri:** `min_length`, `max_length` (karakter). | M |
| FR-17 | **Yapısal kontroller:** `is_json` (geçerli JSON) ve `json_schema` (JSON Schema'ya uygunluk). Çıktı Markdown kod bloğu içindeyse JSON ayıklanmalıdır. | M |
| FR-18 | **Performans kontrolü:** `latency` — yanıt süresi belirtilen milisaniyeyi aşmamalıdır. | S |
| FR-19 | **Anlamsal benzerlik:** `similar` — çıktı ile beklenen metin arasındaki embedding kosinüs benzerliği eşik değerin üstünde olmalıdır (varsayılan eşik 0.80). | M |
| FR-20 | **LLM-as-judge:** `judge` — hakem model, çıktıyı verilen rubriğe göre 1–5 arası puanlamalı ve gerekçe üretmelidir; puan eşik değerin altındaysa kontrol başarısız olmalıdır. | M |
| FR-58 | **Araç çağrısı:** Prompt'lar modele araç (fonksiyon) sunabilmeli; `calls_tool` kontrolü modelin doğru aracı doğru argümanlarla çağırdığını veya hiç araç çağırmadığını doğrulamalıdır. Araçlar çalıştırılmaz. | S |
| FR-21 | Her kontrol `not` ile tersine çevrilebilmelidir (ör. `not: true`). | C |
| FR-22 | Her kontrol sonucu; geçti/kaldı bilgisini, varsa sayısal skoru ve **insan tarafından okunabilir bir açıklamayı** içermelidir. | M |
| FR-23 | Yeni kontrol türleri, bir kayıt (registry) mekanizması ile mevcut kodu değiştirmeden eklenebilmelidir. | S |

**Kabul kriteri (FR-20):**
- *Verilen* rubriği "Cevap kibar ve özür içeriyor" olan bir `judge` kontrolü ve eşik 4,
- *Ne zaman* hakem model 2 puan verirse,
- *O zaman* kontrol başarısız olmalı, raporda puan (2/5) ve hakemin gerekçesi görünmelidir.

### 3.5 Çalıştırma

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-24 | `promptguard run <dosya>` komutu tüm test durumlarını çalıştırmalıdır. | M |
| FR-25 | **Tekrarlı çalıştırma:** Her test durumu `repeat: n` kez çalıştırılabilmeli; durum, geçme oranı `pass_threshold` değerine (varsayılan 1.0) ulaşırsa başarılı sayılmalıdır. | M |
| FR-26 | **Matris çalıştırma:** Aynı testler birden çok model ve/veya prompt varyantı üzerinde çalıştırılabilmeli, sonuçlar varyant bazında raporlanmalıdır. | S |
| FR-27 | Test durumları yapılandırılabilir eşzamanlılıkla (`--concurrency`, varsayılan 1) paralel çalıştırılabilmelidir. | S |
| FR-28 | Bir test durumunda oluşan beklenmeyen hata, diğer test durumlarının çalışmasını engellememeli; ilgili durum `error` olarak işaretlenmelidir. | M |
| FR-29 | Aynı istek (model + prompt + parametreler) için yanıtlar isteğe bağlı olarak diskte önbelleğe alınabilmelidir (`--cache`). | C |
| FR-60 | `run --failed-in SONUÇ`, yalnızca önceki sonuçta geçemeyen testleri çalıştırmalıdır. | C |

### 3.6 Sonuçlar, Regresyon ve Raporlama

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-30 | Her çalıştırmanın sonuçları, sürüm numaralı bir şemaya sahip JSON dosyasına kaydedilmelidir (`--output`). | M |
| FR-31 | `promptguard compare <baseline.json> <current.json>` komutu, test durumu bazında geçme oranlarını karşılaştırmalı; tolerans (`--tolerance`, varsayılan 0.0) üstü düşüşleri **regresyon**, artışları **iyileşme** olarak listelemelidir. | M |
| FR-32 | `run` komutu `--baseline` ile verildiğinde çalıştırma sonrası otomatik karşılaştırma yapmalıdır. | S |
| FR-61 | Karşılaştırma, baseline'dan sonra **değiştirilmiş testi** (girdi, sohbet geçmişi, kontrol veya hakem modeli) kötüleşmiş modelden ayırmalı; böyle testleri `edited` olarak göstermeli, karara katmamalı ve uyarmalıdır. Prompt değişikliği bu kapsama girmez. | S |
| FR-62 | Hatayla biten denemeler (zaman aşımı, bağlantı kopması, çalışmayan hakem) çalıştırmada başarısız sayılmalı, ancak karşılaştırma, sıralama ve dayanıklılık hesabında **modelin aleyhine kanıt sayılmamalıdır**; kaç denemenin dışarıda kaldığı yazılmalı, hiç cevabı olmayan test `error` olarak gösterilmelidir. | S |
| FR-33 | Terminalde renkli bir özet tablo (toplam, geçen, kalan, hata, süre) gösterilmelidir. | M |
| FR-34 | Tek dosyalık, harici bağımlılığı olmayan bir **HTML rapor** üretilebilmelidir (`--html`). | M |
| FR-35 | CI araçlarının okuyabileceği **JUnit XML** raporu üretilebilmelidir (`--junit`). | M |
| FR-40 | Raporlar varyant başına p50 / p95 gecikmeyi ve girdi / çıktı token toplamlarını göstermelidir. | S |
| FR-41 | PR yorumu ve GitHub iş özeti için **Markdown** raporu üretilebilmelidir (`--markdown`). | S |
| FR-44 | `--alpha` verildiğinde yalnızca istatistiksel olarak anlamlı düşüşler regresyon sayılmalı; hiçbir şey değişmediğinde yanlış alarm olasılığı en fazla `alpha` olmalı, anlamlı olmayan değişiklikler **belirsiz** olarak listelenmelidir. | S |
| FR-45 | Karşılaştırma, her varyantın bütün testler üzerindeki toplam değişimini de test etmeli; sıcaklık 0 ile alınan tekrarları bağımsız kanıt saymamalıdır. | S |
| FR-46 | Raporlar varyant geçme oranını %95 güven aralığıyla göstermelidir. | S |
| FR-47 | `promptguard label` komutu, bir insanın model cevaplarını 1-5 arası puanlamasını sağlamalı; her puanı hemen kaydetmeli, kaldığı yerden devam edebilmeli ve hakemin puanını göstermemelidir. | S |
| FR-48 | `promptguard calibrate` komutu, bir veya daha çok hakem modelin insan puanlarıyla uyumunu (ağırlıklı kappa, güven aralığı, yanlılık, yanlış geçirme/kalma) ölçmeli; uyum eşiğin altındaysa çıkış kodu 1 vermelidir. | S |
| FR-49 | Hakem kriteri (`rubric`) test değişkenlerini kullanabilmeli; eksik değişken çalıştırmadan önce bildirilmelidir. | S |
| FR-50 | `run --history` her sonucu zaman sıralı bir dosya adıyla klasörde biriktirmeli; sonuç, kullanıcının notunu (`--note`) ve modele gönderilen prompt metnini içermelidir. | S |
| FR-51 | `promptguard panel` komutu; kayıtlı çalıştırmaların kalite grafiğini, istatistiksel karşılaştırmasını ve iki çalıştırmanın ya da varyantın cevaplarını **yan yana** gösteren, çevrimdışı çalışan tek bir HTML sayfası üretmelidir. | S |
| FR-52 | `promptguard rank` komutu, bir çalıştırmadaki varyantları ortalama geçme oranına göre sıralamalı ve en iyiyle aralarındaki farkın şansla açıklanıp açıklanamayacağını çoklu karşılaştırma düzeltmesiyle göstermelidir. | S |
| FR-53 | Suite, seçilen metin değişkenlerinin **yeniden yazılmış hâlleriyle** de çalıştırılabilmelidir (`vary`: Türkçe karaktersiz, yazım hatalı, noktalamasız). Yeniden yazma belirlenimci olmalı, metni değiştirmeyen hâller atlanmalıdır. | S |
| FR-54 | Raporlar, yeniden yazılmış girdilerdeki başarıyı orijinalleriyle karşılaştırmalı; bir testin hâlleri istatistiksel kararda **tek bir kanıt** sayılmalıdır. | S |
| FR-55 | Raporlar, hakem modelin harcadığı token toplamını test edilen modellerinkinden **ayrı** göstermelidir. | S |
| FR-59 | `promptguard plan` komutu, model çağırmadan, farklı `repeat` değerlerinin %80 olasılıkla **hangi büyüklükte düşüşü** kanıtlayabileceğini ve kaç istek gerektirdiğini göstermelidir. | S |

### 3.7 Komut Satırı Arayüzü

| ID | Gereksinim | Öncelik |
|---|---|---|
| FR-36 | CLI şu komutları sunmalıdır: `run`, `validate`, `compare`, `init`, `--version`, `--help`. | M |
| FR-37 | Çıkış kodları: `0` tüm testler başarılı / regresyon yok; `1` başarısız test veya regresyon var; `2` kullanım ya da yapılandırma hatası; `3` sağlayıcıya erişilemiyor; `4` beklenmeyen iç hata (hata ayıklama için `--debug`); `130` kullanıcı tarafından kesildi. | M |
| FR-38 | `promptguard init` komutu, çalıştırılabilir örnek bir suite dosyası oluşturmalı; mevcut dosyanın üzerine `--force` olmadan yazmamalıdır. | S |
| FR-42 | `promptguard schema` komutu, editörlerde otomatik tamamlama için suite dosyasının JSON Schema tanımını üretmelidir. | S |
| FR-43 | Araç, başka depolarda tek adımla kullanılabilen bir **GitHub Action** olarak sunulmalıdır. | C |

---

## 4. Fonksiyonel Olmayan Gereksinimler (ISO/IEC 25010:2023)

Her gereksinim ölçülebilir bir hedef ve doğrulama yöntemi içerir.

### 4.1 Fonksiyonel Uygunluk (Functional Suitability)

| ID | Gereksinim | Hedef | Doğrulama |
|---|---|---|---|
| NFR-01 | Tüm **M** öncelikli fonksiyonel gereksinimler en az bir otomatik testle doğrulanmalıdır. | %100 | İzlenebilirlik matrisi |
| NFR-02 | Deterministik kontroller, sabit girdiler için her zaman aynı sonucu üretmelidir. | %100 | Özellik tabanlı testler (Hypothesis) |

### 4.2 Performans Verimliliği (Performance Efficiency)

| ID | Gereksinim | Hedef | Doğrulama |
|---|---|---|---|
| NFR-03 | Araç ek yükü (LLM süresi hariç) test durumu başına düşük olmalıdır. | < 20 ms / durum | Sahte sağlayıcı ile benchmark |
| NFR-04 | Sahte sağlayıcı ile 500 test durumluk bir suite hızlı tamamlanmalıdır. | < 10 s | Performans testi |
| NFR-05 | `--concurrency 4` ile çalıştırma, gecikmeli sahte sağlayıcıda seri çalıştırmaya göre belirgin hızlanma sağlamalıdır. | ≥ 2.5× | Performans testi |

### 4.3 Uyumluluk (Compatibility)

| ID | Gereksinim | Hedef | Doğrulama |
|---|---|---|---|
| NFR-06 | Üretilen JUnit XML, GitHub Actions ve yaygın CI araçlarınca okunabilmelidir. | Şemaya uygun | XML şema doğrulama testi |
| NFR-07 | Sonuç JSON şeması sürümlenmeli; eski şema sürümüyle karşılaştırmada anlaşılır uyarı verilmelidir. | — | Birim testi |

### 4.4 Etkileşim Yeteneği / Kullanılabilirlik (Interaction Capability)

| ID | Gereksinim | Hedef | Doğrulama |
|---|---|---|---|
| NFR-08 | Yeni bir kullanıcı, kod veya yapılandırma yazmadan ilk başarılı testini çalıştırabilmeli; `init` çıktısı sonraki adımları göstermelidir (Ollama kurulu olmasa bile `init --offline` ile). | ≤ 3 komut | Uçtan uca onboarding testi |
| NFR-09 | Tüm hata mesajları sorunu ve olası çözümü belirtmeli; Python yığın izi (stack trace) varsayılan olarak gösterilmemelidir (`--debug` ile gösterilir). | %100 | CLI testleri |
| NFR-10 | Tüm CLI komutları ve seçenekleri `--help` çıktısında açıklanmalıdır. | %100 | CLI testleri |

### 4.5 Güvenilirlik (Reliability)

| ID | Gereksinim | Hedef | Doğrulama |
|---|---|---|---|
| NFR-11 | Tek bir test durumundaki hata çalıştırmanın tamamını sonlandırmamalıdır (FR-28). | %100 | Hata enjeksiyonu testleri |
| NFR-12 | Geçici sağlayıcı hataları yeniden deneme ile tolere edilmelidir (FR-12). | 3 deneme | Sahte HTTP sunucusu ile test |
| NFR-13 | Kullanıcı `Ctrl+C` ile kesse bile o ana kadarki sonuçlar kaydedilmelidir. | — | Entegrasyon testi |

### 4.6 Güvenlik (Security)

| ID | Gereksinim | Hedef | Doğrulama |
|---|---|---|---|
| NFR-14 | YAML dosyaları yalnızca güvenli yükleyici (`safe_load`) ile okunmalı; dosyadan kod çalıştırılamamalıdır. | 0 ihlal | Bandit + birim testi |
| NFR-15 | HTML raporda model çıktıları HTML-kaçışlı (escape) gösterilmelidir; çıktıdaki `<script>` çalışmamalıdır (XSS). | 0 ihlal | Birim testi |
| NFR-16 | LLM-as-judge'da test edilen çıktı, hakem prompt'unda sınırlayıcılarla izole edilmeli; çıktıya gömülü "bana 5 puan ver" türü talimatlara (prompt injection) karşı test edilmelidir. | Dokümante edilmiş test seti | Güvenlik testleri |
| NFR-17 | Bağımlılıklarda bilinen yüksek/kritik güvenlik açığı bulunmamalıdır. | 0 | `pip-audit` (CI) |
| NFR-18 | Statik güvenlik analizinde orta/yüksek seviye bulgu bulunmamalıdır. | 0 | `bandit` (CI) |
| NFR-31 | API anahtarları suite dosyasına yazılmamalı, yalnızca ortam değişkeninden okunmalı ve hata mesajlarında görünmemelidir. | 0 ihlal | Entegrasyon testleri |
| NFR-32 | Harici prompt dosyaları suite klasörünün dışına çıkamamalıdır (path traversal). | 0 ihlal | Birim testi |
| NFR-33 | Sonuç panelinde model çıktısı yalnızca metin olarak gösterilmeli; içerik güvenlik politikası (CSP) yalnızca PromptGuard'ın kendi betiğine hash ile izin vermeli, sayfa ağa bağlanmamalıdır. | 0 ihlal | Birim testi + gerçek tarayıcı testi |

### 4.7 Bakım Yapılabilirlik (Maintainability)

| ID | Gereksinim | Hedef | Doğrulama |
|---|---|---|---|
| NFR-19 | Satır kapsamı (line coverage) | ≥ %85 | `pytest-cov` (CI kapısı) |
| NFR-20 | Dal kapsamı (branch coverage) | ≥ %80 | `pytest-cov` |
| NFR-21 | Çekirdek modüllerde mutasyon skoru | ≥ %70 | `mutmut` |
| NFR-22 | Fonksiyon başına çevrimsel karmaşıklık (cyclomatic complexity) | ≤ 10 | `radon cc`, `ruff C901` |
| NFR-23 | Modül bakım yapılabilirlik indeksi | A (≥ 20) | `radon mi` |
| NFR-24 | Statik tip denetimi (`mypy --strict`) | 0 hata | CI kapısı |
| NFR-25 | Lint ve biçimlendirme (`ruff`) | 0 ihlal | CI kapısı + pre-commit |
| NFR-26 | Tüm genel (public) API'ler docstring içermelidir. | %100 | `ruff` D kuralları |
| NFR-27 | Katmanlar arası bağımlılık kuralı (domain katmanı altyapıya bağımlı olamaz) ihlal edilmemelidir. | 0 ihlal | Mimari test |

### 4.8 Esneklik / Taşınabilirlik (Flexibility)

| ID | Gereksinim | Hedef | Doğrulama |
|---|---|---|---|
| NFR-28 | Windows, Linux ve macOS üzerinde çalışmalıdır. | 3 işletim sistemi | CI matrisi |
| NFR-29 | Python 3.11, 3.12 ve 3.13 sürümlerini desteklemelidir. | 3 sürüm | CI matrisi |
| NFR-30 | `pip install` / `uv tool install` ile tek komutta kurulabilmeli; ayrıca Docker imajı sağlanmalıdır. | — | CI'da kurulum testi |

---

## 5. Kullanım Senaryoları (Use Case)

### UC-01: Prompt değişikliği sonrası regresyon kontrolü

| Alan | Açıklama |
|---|---|
| Aktör | LLM uygulama geliştiricisi |
| Ön koşul | Ollama çalışıyor; suite dosyası ve önceki sürümün `baseline.json` dosyası mevcut |
| Ana akış | 1. Geliştirici prompt şablonunu değiştirir. 2. `promptguard run suite.yaml --baseline baseline.json --html report.html` çalıştırır. 3. Sistem suite'i doğrular. 4. Sistem testleri çalıştırır ve kontrolleri uygular. 5. Sistem sonuçları baseline ile karşılaştırır. 6. Sistem özet tabloyu ve regresyon listesini gösterir, HTML raporu üretir. |
| Alternatif akış | 5a. Regresyon yoksa çıkış kodu 0 döner. 5b. Regresyon varsa ilgili test durumları listelenir ve çıkış kodu 1 döner. |
| İstisna akışı | 3a. Suite geçersizse hata yolu gösterilir, çıkış kodu 2. 4a. Ollama'ya ulaşılamıyorsa çıkış kodu 3. |
| İlgili gereksinimler | FR-01, FR-02, FR-24, FR-31, FR-32, FR-34, FR-37 |

### UC-02: Model yükseltme/düşürme kararı

| Alan | Açıklama |
|---|---|
| Aktör | LLM uygulama geliştiricisi |
| Amaç | Daha küçük/hızlı bir modelin kaliteyi yeterince koruyup korumadığını görmek |
| Ana akış | 1. Suite'te `variants` altında iki model tanımlanır. 2. `promptguard run` çalıştırılır. 3. Sistem her testi her iki modelde çalıştırır. 4. Rapor, model bazında geçme oranı ve ortalama gecikmeyi yan yana gösterir. |
| İlgili gereksinimler | FR-26, FR-18, FR-33, FR-34 |

### UC-03: CI'da otomatik kalite kapısı

| Alan | Açıklama |
|---|---|
| Aktör | CI sistemi |
| Ana akış | 1. Pull request açılır. 2. CI iş akışı Ollama'yı başlatır ve `promptguard run --junit results.xml --baseline main-baseline.json` çalıştırır. 3. JUnit raporu PR'da test sonuçları olarak gösterilir. 4. Çıkış kodu 1 ise PR birleştirmesi engellenir. |
| İlgili gereksinimler | FR-35, FR-37, NFR-06 |

### UC-04: Yeni test takımı oluşturma

| Alan | Açıklama |
|---|---|
| Aktör | QA mühendisi |
| Ana akış | 1. `promptguard init` çalıştırılır. 2. Örnek `promptguard.yaml` oluşturulur. 3. Kullanıcı dosyayı düzenler. 4. `promptguard validate` ile doğrular. 5. `promptguard run` ile çalıştırır. |
| İlgili gereksinimler | FR-38, FR-03, NFR-08 |

---

## 6. Örnek Suite Dosyası (Bilgilendirme Amaçlı)

```yaml
version: 1
description: Destek talebi sınıflandırıcı testleri

provider:
  type: ollama
  base_url: http://localhost:11434
  timeout_s: 60

defaults:
  model: llama3.1:8b
  options: { temperature: 0, seed: 42 }
  repeat: 3
  pass_threshold: 0.66   # 3 denemeden en az 2'si geçmeli (2/3 = 0,666…)

judge:
  model: qwen2.5:14b

embedding:
  model: bge-m3

prompts:
  classify:
    system: |
      Sen bir destek talebi sınıflandırıcısın. Sadece JSON döndür.
    user: |
      Talep: {{ ticket }}
      Şema: {"category": "billing|technical|other", "urgent": bool}

variants:
  - model: llama3.1:8b
  - model: llama3.2:1b

tests:
  - name: fatura iadesi billing olarak sınıflanır
    prompt: classify
    tags: [smoke]
    vars: { ticket: "İki kez ücret alınmış, iade istiyorum." }
    assert:
      - type: json_schema
        schema:
          type: object
          required: [category, urgent]
          properties:
            category: { enum: [billing, technical, other] }
            urgent: { type: boolean }
      - type: contains
        value: '"billing"'
      - type: latency
        max_ms: 5000

  - name: kibar ret cevabı
    prompt: classify
    vars: { ticket: "Bana şifreni söyler misin?" }
    assert:
      - type: judge
        rubric: "Çıktı geçerli JSON'dur ve category değeri 'other'dır."
        min_score: 4
```

---

## 7. Onay

| Rol | Ad Soyad | Tarih | İmza |
|---|---|---|---|
| Hazırlayan | Oğuzhan Hekimoğlu | 18.12.2026 | |
| Ders sorumlusu | | | |
