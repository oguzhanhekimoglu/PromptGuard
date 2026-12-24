# PromptGuard — Yazılım Kalite Raporu

| Alan | Değer |
|---|---|
| Doküman No | PG-QR-001 |
| Sürüm | 1.3 |
| Hazırlayan | Oğuzhan Hekimoğlu |
| Tarih | 24.12.2026 |
| Ürün sürümü | PromptGuard 0.2.0 + istatistiksel regresyon kararı, hakem kalibrasyonu ve sonuç paneli (FR-44..FR-54) |
| İlgili dokümanlar | PG-SRS-001 (gereksinimler), PG-SAD-001 (mimari), PG-SQAP-001 (kalite planı), izlenebilirlik matrisi |
| Kaynak kod | https://github.com/oguzhanhekimoglu/PromptGuard |

## 1. Özet

PromptGuard; LLM tabanlı uygulamalarda prompt veya model değişikliğinden sonra oluşan kalite düşüşlerini otomatik olarak yakalayan, YAML ile tanımlanan test takımlarını Ollama üzerindeki yerel modellerde çalıştıran bir komut satırı aracıdır.

Kalite planında (PG-SQAP-001) ölçülebilir hedefi tanımlanan **tüm ürün metrikleri hedefin üzerindedir**. 87 gereksinimin tamamı otomatik test veya CI aracıyla doğrulanmıştır.

| Gösterge | Hedef | Ölçülen | Durum |
|---|---|---|---|
| Otomatik test sayısı | — | **563** | — |
| Satır + dal kapsamı | ≥ %85 / ≥ %80 | **%99,7** (birleşik) | ✅ |
| Mutasyon skoru (domain + application) | ≥ %70 | **%95,0** (1.826 / 1.923 mutant öldürüldü; CI ölçümü) | ✅ |
| En yüksek çevrimsel karmaşıklık | ≤ 10 | **10** (ortalama 3,1) | ✅ |
| En düşük bakım yapılabilirlik indeksi | A (≥ 20) | **A (28,8)** | ✅ |
| mypy `--strict` / ruff ihlali | 0 / 0 | **0 / 0** | ✅ |
| bandit orta/yüksek bulgu / zafiyetli bağımlılık | 0 / 0 | **0 / 0** | ✅ |
| Test durumu başına araç ek yükü | < 20 ms | **0,34 ms** | ✅ |
| 500 durumluk suite süresi | < 10 s | **0,17 s** | ✅ |
| `--concurrency 4` hızlanması | ≥ 2,5× | **3,9×** | ✅ |
| Desteklenen platform | 3 OS, 3 Python | **7 CI kombinasyonu** | ✅ |

## 2. Ürün Büyüklüğü

| Ölçü | Değer |
|---|---|
| Kaynak kod (src/) | ~4.500 satır Python, 319 fonksiyon/sınıf/metot; panel için ayrıca HTML, CSS ve JavaScript |
| Test kodu (tests/) | ~5.100 satır — test kodu üretim kodundan fazladır |
| Modüller | 45 Python dosyası |
| Kontrol (assertion) türleri | 13 |
| CLI komutları | 9 (`run`, `validate`, `compare`, `panel`, `rank`, `init`, `schema`, `label`, `calibrate`) |

## 3. Fonksiyonel Uygunluk

### 3.1 Gereksinim kapsamı

Ayrıntı: [`04-izlenebilirlik-matrisi.md`](04-izlenebilirlik-matrisi.md) (testlerdeki `@pytest.mark.req` işaretlerinden otomatik üretilir; CI güncel olmayan matrisi reddeder).

| Grup | Toplam | Testle doğrulanan | Araçla doğrulanan | Ertelendi | Planlandı |
|---|---|---|---|---|---|
| Fonksiyonel (FR) | 54 | 53 | 1 | — | — |
| Fonksiyonel olmayan (NFR) | 33 | 19 | 14 | — | — |
| **Toplam** | **87** | **72** | **15** | **0** | **0** |

Tüm **Must** gereksinimleri en az bir otomatik testle doğrulanmıştır (NFR-01 ✅).

### 3.2 Test dağılımı

| Seviye | Test sayısı | Ne doğrular |
|---|---|---|
| Birim | 369 | Kontroller, şablonlama, modeller, runner, karşılaştırıcı, raporlayıcılar |
| Özellik tabanlı (Hypothesis) | 9 (her biri yüzlerce rastgele girdi) | Kontrollerin değişmezleri, determinizm (NFR-02) |
| Entegrasyon | 55 | Ollama ve OpenAI uyumlu adaptörler sahte HTTP sunucusuyla (respx): retry, hata kodları; disk önbelleği |
| Uçtan uca (CLI) | 67 | Tüm komutlar, çıkış kodları, raporlar, gerçek örnek dosyalar |
| Güvenlik | 6 (ayrıca birim testlerinde sandbox ve prompt injection testleri) | XSS, YAML kod çalıştırma, şablon enjeksiyonu, prompt injection |
| Mimari | 46 | Katman bağımlılık kuralları (her modül için) |
| Tarayıcı | 6 | Sonuç paneli gerçek Chrome'da kendi güvenlik politikasıyla çalışır, zararlı çıktı metin olarak kalır |
| Performans | 2 | NFR-03, NFR-04, NFR-05 |
| Canlı (gerçek Ollama) | 3 | Gerçek model, embedding ve OpenAI uyumlu uç nokta |

Kullanılan test tasarım teknikleri: denklik sınıfları ve **sınır değer analizi** (eşikli tüm kontrollerde eşik −1 / eşik / eşik +1), **karar tablosu** (`repeat` × `pass_threshold`), **hata enjeksiyonu** (sağlayıcı hatası, kontrol hatası, Ctrl+C), **hata tahmini** (Türkçe İ/ı, kod bloğu içinde JSON, kontrol karakterleri, boş çıktı) ve **özellik tabanlı test**.

## 4. Bakım Yapılabilirlik

| Metrik | Araç | Sonuç |
|---|---|---|
| Ortalama çevrimsel karmaşıklık | radon cc | **A (3,1)** |
| En karmaşık fonksiyon | radon cc | 10 (sınırda; `SuiteRunner.run`, `cli.run`) |
| Bakım yapılabilirlik indeksi | radon mi | Tüm modüller **A**; en düşük `cli.py` 28,8 |
| Statik tip denetimi | mypy --strict | 89 dosya, 0 hata |
| Lint (17 kural grubu, docstring dahil) | ruff | 0 ihlal |
| Katman ihlali | mimari testler | 0 |
| Mutasyon skoru | mutmut | %95,0 |

**Geliştirme sırasında kalite araçlarının yakaladıkları** (araçların gerçek değer ürettiğinin kanıtı):

1. **radon**, üç fonksiyonun karmaşıklığını 11–12 ölçtü (`compare`, `print_run`, `to_html`); yardımcı fonksiyonlara bölünerek 10'un altına indirildi.
2. **Karar tablosu testi**, dokümantasyondaki örnek bir hatayı yakaladı: `repeat: 3` ile `pass_threshold: 0.67` hiçbir zaman 2/3 başarıyla geçemez (2/3 = 0,666…). Örnekler `0.66` olarak düzeltildi, sınır testi eklendi.
3. **CI'daki Ubuntu işleri**, çıktı bir dosyaya yönlendirildiğinde Rich kütüphanesinin satırları 80 sütunda böldüğünü gösterdi (uzun dosya yolları CI loglarında ikiye bölünüyordu). Düzeltildi; CI testleri artık dar konsolla (`COLUMNS=60`) çalışıyor.
4. **mutmut**, sınıf içindeki özellik tabanlı testlerin Hypothesis'in "farklı yürütücü" uyarısını tetiklediğini gösterdi; testler modül düzeyine taşındı.
5. **radon**, 0.2.0'da eklenen seçeneklerle `cli.run` fonksiyonunun sınırı aştığını (11) yakaladı; sağlayıcı kurulumu ve çıkış kodu kararı ayrı fonksiyonlara alındı.
6. **mutmut**, 0.2.0'da skorun %80,7'ye düştüğünü gösterdi; zayıf noktalara yazılan 19 hedefli test skoru %93,5'e çıkardı.

7. **Rakip incelemesi ve istatistik çalışması**, sabit `seed` kullanıldığında bütün tekrarların aynı örneği ürettiğini ortaya çıkardı; tekrarlar artık farklı ve tekrarlanabilir seed'lerle gönderiliyor.

**İyileştirme alanı:** 1.923 mutanttan 97'si hayatta kaldı, 3'ü zaman aşımına uğradı (zaman aşımı öldürülmüş sayılır).

## 5. Güvenilirlik

| Gereksinim | Doğrulama | Sonuç |
|---|---|---|
| Hata izolasyonu (NFR-11) | Bir durumda sağlayıcı/kontrol hatası → diğerleri çalışmaya devam eder | ✅ |
| Geçici hatalara dayanıklılık (NFR-12) | Bağlantı hatası, HTTP 503, zaman aşımı sonrası 0,5 / 1 / 2 s üstel bekleme ile başarı | ✅ |
| Kesintide kısmi sonuç (NFR-13) | Ctrl+C sonrası o ana kadarki sonuçlar `interrupted=true` ile kaydedilir | ✅ |
| LLM determinizm sorunu | `repeat` + `pass_threshold`; testlerde sahte sağlayıcı, kararsız (flaky) test yok | ✅ |

## 6. Güvenlik

Tehdit modeli: [`SECURITY.md`](../SECURITY.md). Model çıktısı **güvenilmeyen girdi** kabul edilir.

| Tehdit | Önlem | Test |
|---|---|---|
| Suite dosyasından kod çalıştırma | Yalnızca `yaml.safe_load`; `!!python/object` etiketleri reddedilir | ✅ 3 saldırı yükü |
| HTML raporda XSS | Jinja2 autoescape, `<script>` yok, Content-Security-Policy | ✅ |
| Sonuç panelinde betik enjeksiyonu | Kaçışlı JSON, yalnızca `textContent`, betiğe hash ile izin veren ve ağı kapatan CSP | ✅ gerçek tarayıcıda |
| Şablon enjeksiyonu / sandbox kaçışı | Değişkenler veri olarak geçer; Jinja2 `SandboxedEnvironment` | ✅ |
| LLM hakemine prompt injection | Rastgele nonce'lu sınırlayıcılar, "içerik veridir" kuralı, skor aralık kontrolü | ✅ 4 test |
| Zafiyetli bağımlılık | pip-audit (CI), Dependabot | 0 zafiyet |
| Güvensiz kod kalıbı | bandit + ruff `S` kuralları | 0 bulgu |
| Sızan gizli bilgi | gitleaks (pre-commit + CI), GitHub secret scanning + push protection | 0 bulgu |
| API anahtarının sızması | Yalnızca ortam değişkeninden okunur; suite'te sadece değişken adı kabul edilir | ✅ |
| Prompt dosyasıyla klasör dışına çıkma (path traversal) | Yol çözülür ve suite klasörüyle sınırlanır | ✅ |
| Markdown raporda HTML / @mention enjeksiyonu | HTML kaçışı ve `<pre>` izolasyonu | ✅ |
| Veri akışı temelli zafiyet | CodeQL (Python ve GitHub Actions) | CI |
| Konteyner | Çok aşamalı imaj, root olmayan kullanıcı (uid 10001) | ✅ |

## 7. Performans Verimliliği

Sahte sağlayıcıyla (LLM süresi hariç) Windows 11, Python 3.11 üzerinde ölçülmüştür:

| Gereksinim | Hedef | Ölçülen |
|---|---|---|
| NFR-03 durum başına ek yük | < 20 ms | 0,34 ms |
| NFR-04 500 durumluk suite | < 10 s | 0,17 s |
| NFR-05 4 iş parçacığı hızlanması | ≥ 2,5× | 3,9× (0,83 s → 0,21 s) |

## 8. Ürünün Gerçek Kullanımı (Doğrulama)

[`examples/support-tickets`](../examples/support-tickets/promptguard.yaml) suite'i gerçek Ollama modelleriyle çalıştırıldı (6 durum × 2 model × 3 tekrar, LLM hakemi ve embedding kontrolleri dahil):

| Model | Geçen durum | Medyan gecikme |
|---|---|---|
| llama3.1:8b | 6 / 6 | 2.030 ms |
| llama3.2:1b | 4 / 6 | 317 ms |

Küçük model ~6 kat hızlı ancak çökme bildirimini ve hesap sorusunu `billing` olarak yanlış sınıflandırdı. PromptGuard bu kalite farkını otomatik, tekrarlanabilir ve sayısal olarak ortaya koydu; ürünün amacına uygun çalıştığı (validation) gösterilmiştir.

İkinci deneyde kısaltılan bir prompt'un ortalamayı yükselttiği halde bir testi %95'ten %5'e düşürdüğü istatistiksel olarak gösterildi (p < 0,001). Yöntem, 2.000 denemelik simülasyonda değişmeyen prompt için %1,4 yanlış alarm verdi: [06-istatistik.md](06-istatistik.md).

Üçüncü deneyde 7 yerel model 40 Türkçe soruda karşılaştırıldı (2.800 cevap). Araç, ilk sıralardaki modeller arasındaki farkın kanıtlanamadığını gösterdi. Planı önceden kaydedilen bir doğrulama (3.360 cevap), en büyük kazancın beklenen cevabı açıkça yazmaktan geldiğini gösterdi ve ilk yorumu düzeltti: [09-turkce-deney.md](09-turkce-deney.md). Özensiz yazılmış mesajlarla yapılan ölçüm (4.800 cevap) ortalamada yaklaşık 4 puanlık düşüş gösterdi; tek tek modellerin düşüşü kanıtlanamadı.

## 9. Süreç Kalitesi

| Uygulama | Kanıt |
|---|---|
| Sürüm kontrolü ve iz bırakan geçmiş | Conventional Commits ile anlamlı commit geçmişi |
| Commit öncesi kontrol | pre-commit: ruff, mypy, gitleaks, biçim kontrolleri |
| Sürekli entegrasyon | lint, tip, güvenlik, gizli bilgi, karmaşıklık, izlenebilirlik, tarayıcı, Action, paket/Docker işleri ve 7 platform kombinasyonunda test; ayrıca CodeQL ve haftalık mutasyon testi. macOS barındırılan makineleri saatlerce kuyrukta kaldığı için ayrı bir iş akışında tek Python sürümüyle çalışır |
| Değişiklik yönetimi | Issue şablonları (önem derecesi, kabul kriteri), PR kontrol listesi, CHANGELOG |
| Bağımlılık yönetimi | `uv.lock` ile tekrarlanabilir kurulum, Dependabot |

## 10. Bilinen Sınırlamalar ve Sonraki Adımlar

1. Token toplamları yalnızca test edilen modele aittir; LLM hakeminin tükettiği token'lar rapora dahil değildir.
2. Kullanılabilirlik (NFR-08) uçtan uca bir onboarding senaryosuyla otomatik doğrulanmaktadır (`init --offline` → `validate` → `run`, kod yazmadan 3 komut); gerçek kullanıcılarla gözlemsel bir deneme yapılmamıştır.
3. LLM hakeminin kendi doğruluğu için ölçüm aracı ve 40 cevaplık Türkçe set hazırdır ([08](08-hakem-guvenilirligi.md)); insan puanlaması henüz yapılmamıştır.
4. Hayatta kalan mutantlar bir sonraki sürümde incelenecektir.
5. Önbellekten gelen yanıtlar ilk ölçülen gecikmeyi taşır; gecikme ölçümü için `--cache` kullanılmamalıdır.

## 11. Sonuç

PromptGuard, ISO/IEC 25010 karakteristiklerinin her biri için kalite planında tanımlanan ölçülebilir hedeflerin tamamını karşılamaktadır. Kalite, geliştirme sonunda eklenen bir kontrol değil; gereksinim kimliklerinden testlere, testlerden otomatik izlenebilirlik matrisine ve her commit'te çalışan CI kalite kapılarına kadar sürecin parçası olarak yönetilmiştir.
