# PromptGuard — Yazılım Kalite Raporu

| Alan | Değer |
|---|---|
| Doküman No | PG-QR-001 |
| Sürüm | 1.0 |
| Hazırlayan | Oğuzhan Hekimoğlu |
| Tarih | 18.12.2026 |
| Ürün sürümü | PromptGuard 0.1.0 |
| İlgili dokümanlar | PG-SRS-001 (gereksinimler), PG-SAD-001 (mimari), PG-SQAP-001 (kalite planı), izlenebilirlik matrisi |
| Kaynak kod | https://github.com/oguzhanhekimoglu/PromptGuard |

## 1. Özet

PromptGuard; LLM tabanlı uygulamalarda prompt veya model değişikliğinden sonra oluşan kalite düşüşlerini otomatik olarak yakalayan, YAML ile tanımlanan test takımlarını Ollama üzerindeki yerel modellerde çalıştıran bir komut satırı aracıdır.

Kalite planında (PG-SQAP-001) ölçülebilir hedefi tanımlanan **tüm ürün metrikleri hedefin üzerindedir**. 68 gereksinimin 66'sı otomatik test veya CI aracıyla doğrulanmıştır; kalan 2'si bilinçli olarak ertelenen *Could* öncelikli gereksinimlerdir.

| Gösterge | Hedef | Ölçülen | Durum |
|---|---|---|---|
| Otomatik test sayısı | — | **287** | — |
| Satır + dal kapsamı | ≥ %85 / ≥ %80 | **%99,3** (birleşik) | ✅ |
| Mutasyon skoru (domain + application) | ≥ %70 | **%84,8** (669 / 789 mutant öldürüldü) | ✅ |
| En yüksek çevrimsel karmaşıklık | ≤ 10 | **10** (ortalama 3,0) | ✅ |
| En düşük bakım yapılabilirlik indeksi | A (≥ 20) | **A (37,0)** | ✅ |
| mypy `--strict` / ruff ihlali | 0 / 0 | **0 / 0** | ✅ |
| bandit orta/yüksek bulgu / zafiyetli bağımlılık | 0 / 0 | **0 / 0** | ✅ |
| Test durumu başına araç ek yükü | < 20 ms | **0,56 ms** | ✅ |
| 500 durumluk suite süresi | < 10 s | **0,28 s** | ✅ |
| `--concurrency 4` hızlanması | ≥ 2,5× | **3,9×** | ✅ |
| Desteklenen platform | 3 OS × 3 Python | **9 CI kombinasyonu** | ✅ |

## 2. Ürün Büyüklüğü

| Ölçü | Değer |
|---|---|
| Kaynak kod (src/) | 2.415 satır, 1.500 SLOC, 167 fonksiyon/sınıf/metot |
| Test kodu (tests/) | 2.577 satır — test kodu üretim kodundan büyüktür |
| Modüller | 28 (domain 11, application 3, infrastructure 10, arayüz 4) |
| Kontrol (assertion) türleri | 13 |
| CLI komutları | 4 (`run`, `validate`, `compare`, `init`) |

## 3. Fonksiyonel Uygunluk

### 3.1 Gereksinim kapsamı

Ayrıntı: [`04-izlenebilirlik-matrisi.md`](04-izlenebilirlik-matrisi.md) (testlerdeki `@pytest.mark.req` işaretlerinden otomatik üretilir; CI güncel olmayan matrisi reddeder).

| Grup | Toplam | Testle doğrulanan | Araçla doğrulanan | Ertelendi | Planlandı |
|---|---|---|---|---|---|
| Fonksiyonel (FR) | 38 | 36 | — | 2 (FR-09, FR-29 — *Could*) | — |
| Fonksiyonel olmayan (NFR) | 30 | 16 | 14 | — | — |
| **Toplam** | **68** | **52** | **14** | **2** | **0** |

Tüm **Must** gereksinimleri en az bir otomatik testle doğrulanmıştır (NFR-01 ✅).

### 3.2 Test dağılımı

| Seviye | Test sayısı | Ne doğrular |
|---|---|---|
| Birim | 198 | Kontroller, şablonlama, modeller, runner, karşılaştırıcı, raporlayıcılar |
| Özellik tabanlı (Hypothesis) | 4 (her biri yüzlerce rastgele girdi) | Kontrollerin değişmezleri, determinizm (NFR-02) |
| Entegrasyon | 18 | Ollama adaptörü, sahte HTTP sunucusuyla (respx): retry, hata kodları |
| Uçtan uca (CLI) | 33 | Tüm komutlar, çıkış kodları, raporlar, gerçek örnek dosyalar |
| Güvenlik | 5 (ayrıca birim testlerinde sandbox ve prompt injection testleri) | XSS, YAML kod çalıştırma, şablon enjeksiyonu, prompt injection |
| Mimari | 29 | Katman bağımlılık kuralları (her modül için) |
| Performans | 2 | NFR-03, NFR-04, NFR-05 |
| Canlı (gerçek Ollama) | 2 | Gerçek model ve embedding entegrasyonu |

Kullanılan test tasarım teknikleri: denklik sınıfları ve **sınır değer analizi** (eşikli tüm kontrollerde eşik −1 / eşik / eşik +1), **karar tablosu** (`repeat` × `pass_threshold`), **hata enjeksiyonu** (sağlayıcı hatası, kontrol hatası, Ctrl+C), **hata tahmini** (Türkçe İ/ı, kod bloğu içinde JSON, kontrol karakterleri, boş çıktı) ve **özellik tabanlı test**.

## 4. Bakım Yapılabilirlik

| Metrik | Araç | Sonuç |
|---|---|---|
| Ortalama çevrimsel karmaşıklık | radon cc | **A (3,0)** |
| En karmaşık fonksiyon | radon cc | 10 (sınırda; `SuiteRunner.run`, `cli.run`) |
| Bakım yapılabilirlik indeksi | radon mi | Tüm modüller **A**; en düşük `domain/models.py` 37,0 |
| Statik tip denetimi | mypy --strict | 56 dosya, 0 hata |
| Lint (17 kural grubu, docstring dahil) | ruff | 0 ihlal |
| Katman ihlali | mimari testler | 0 |
| Mutasyon skoru | mutmut | %84,8 |

**Geliştirme sırasında kalite araçlarının yakaladıkları** (araçların gerçek değer ürettiğinin kanıtı):

1. **radon**, üç fonksiyonun karmaşıklığını 11–12 ölçtü (`compare`, `print_run`, `to_html`); yardımcı fonksiyonlara bölünerek 10'un altına indirildi.
2. **Karar tablosu testi**, dokümantasyondaki örnek bir hatayı yakaladı: `repeat: 3` ile `pass_threshold: 0.67` hiçbir zaman 2/3 başarıyla geçemez (2/3 = 0,666…). Örnekler `0.66` olarak düzeltildi, sınır testi eklendi.
3. **CI'daki Ubuntu işleri**, çıktı bir dosyaya yönlendirildiğinde Rich kütüphanesinin satırları 80 sütunda böldüğünü gösterdi (uzun dosya yolları CI loglarında ikiye bölünüyordu). Düzeltildi; CI testleri artık dar konsolla (`COLUMNS=60`) çalışıyor.
4. **mutmut**, sınıf içindeki özellik tabanlı testlerin Hypothesis'in "farklı yürütücü" uyarısını tetiklediğini gösterdi; testler modül düzeyine taşındı.

**İyileştirme alanı:** 120 mutant hayatta kaldı. Yoğunlaştıkları yerler: hata mesajı metinleri (`clip`, uyarı mesajları), `extract_json` içindeki alternatif ayrıştırma yolları ve runner'daki zamanlama/kesme mantığı. Bunların bir kısmı davranışı değil yalnızca mesaj metnini değiştiren "eşdeğer mutant"lardır; kalanları için hedefli testler bir sonraki sürümde eklenecektir.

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
| Şablon enjeksiyonu / sandbox kaçışı | Değişkenler veri olarak geçer; Jinja2 `SandboxedEnvironment` | ✅ |
| LLM hakemine prompt injection | Rastgele nonce'lu sınırlayıcılar, "içerik veridir" kuralı, skor aralık kontrolü | ✅ 4 test |
| Zafiyetli bağımlılık | pip-audit (CI), Dependabot | 0 zafiyet |
| Güvensiz kod kalıbı | bandit + ruff `S` kuralları | 0 bulgu |
| Sızan gizli bilgi | gitleaks (pre-commit + CI), GitHub secret scanning + push protection | 0 bulgu |
| Konteyner | Çok aşamalı imaj, root olmayan kullanıcı (uid 10001) | ✅ |

## 7. Performans Verimliliği

Sahte sağlayıcıyla (LLM süresi hariç) Windows 11, Python 3.11 üzerinde ölçülmüştür:

| Gereksinim | Hedef | Ölçülen |
|---|---|---|
| NFR-03 durum başına ek yük | < 20 ms | 0,56 ms |
| NFR-04 500 durumluk suite | < 10 s | 0,28 s |
| NFR-05 4 iş parçacığı hızlanması | ≥ 2,5× | 3,9× (0,82 s → 0,21 s) |

## 8. Ürünün Gerçek Kullanımı (Doğrulama)

[`examples/support-tickets`](../examples/support-tickets/promptguard.yaml) suite'i gerçek Ollama modelleriyle çalıştırıldı (6 durum × 2 model × 3 tekrar, LLM hakemi ve embedding kontrolleri dahil):

| Model | Geçen durum | Medyan gecikme |
|---|---|---|
| llama3.1:8b | 6 / 6 | 2.030 ms |
| llama3.2:1b | 4 / 6 | 317 ms |

Küçük model ~6 kat hızlı ancak çökme bildirimini ve hesap sorusunu `billing` olarak yanlış sınıflandırdı. PromptGuard bu kalite farkını otomatik, tekrarlanabilir ve sayısal olarak ortaya koydu; ürünün amacına uygun çalıştığı (validation) gösterilmiştir.

## 9. Süreç Kalitesi

| Uygulama | Kanıt |
|---|---|
| Sürüm kontrolü ve iz bırakan geçmiş | Conventional Commits ile anlamlı commit geçmişi |
| Commit öncesi kontrol | pre-commit: ruff, mypy, gitleaks, biçim kontrolleri |
| Sürekli entegrasyon | 8 iş + 9 platform kombinasyonu: lint, tip, güvenlik, gizli bilgi, karmaşıklık, izlenebilirlik, test, paket/Docker; ayrıca haftalık mutasyon testi |
| Değişiklik yönetimi | Issue şablonları (önem derecesi, kabul kriteri), PR kontrol listesi, CHANGELOG |
| Bağımlılık yönetimi | `uv.lock` ile tekrarlanabilir kurulum, Dependabot |

## 10. Bilinen Sınırlamalar ve Sonraki Adımlar

1. **FR-09** (prompt'u harici dosyadan okuma) ve **FR-29** (yanıt önbelleği) *Could* önceliğiyle bu sürüme alınmadı.
2. Kullanılabilirlik (NFR-08) uçtan uca bir onboarding senaryosuyla otomatik doğrulanmaktadır (`init --offline` → `validate` → `run`, kod yazmadan 3 komut); gerçek kullanıcılarla gözlemsel bir deneme yapılmamıştır.
3. LLM hakeminin kendi doğruluğu için insan etiketli bir kalibrasyon seti oluşturulması planlanmaktadır.
4. Hayatta kalan mutantlara yönelik hedefli testler eklenecektir.
5. İlk sürümde tek sağlayıcı Ollama'dır; mimari (port & adapter) yeni sağlayıcılara hazırdır.

## 11. Sonuç

PromptGuard, ISO/IEC 25010 karakteristiklerinin her biri için kalite planında tanımlanan ölçülebilir hedeflerin tamamını karşılamaktadır. Kalite, geliştirme sonunda eklenen bir kontrol değil; gereksinim kimliklerinden testlere, testlerden otomatik izlenebilirlik matrisine ve her commit'te çalışan CI kalite kapılarına kadar sürecin parçası olarak yönetilmiştir.
