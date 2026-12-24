# Benzer Araçlar ve PromptGuard'ın Yeri

İnceleme tarihi: 25.12.2026. Bilgiler projelerin kendi belge ve kaynak kodlarından alınmıştır; bu araçlar hızlı değişir.

## 1. İki farklı soru

- **"Uygulamam hâlâ doğru çalışıyor mu?"** → değerlendirme ve regresyon testi: promptfoo, DeepEval, Inspect AI, NeMo Evaluator, **PromptGuard**
- **"Biri modelimi kötüye kullanabilir mi?"** → güvenlik taraması (red teaming): garak, PyRIT, ayrıca promptfoo

## 2. Araçlar

| Araç | Geliştiren | Ne yapar? | İstatistik |
|---|---|---|---|
| [promptfoo](https://github.com/promptfoo/promptfoo) | promptfoo (2026'da OpenAI'a katıldı), MIT | YAML ile değerlendirme, model karşılaştırma, red teaming, web arayüzü, CI | Tekrarlar için Wilson aralığı. İki çalıştırma arasında anlamlılık testine rastlanmadı |
| [garak](https://github.com/NVIDIA/garak) | NVIDIA, Apache-2.0 | Hazır saldırı kataloğuyla model güvenlik taraması | Saldırı başarı oranı için bootstrap güven aralığı |
| [PyRIT](https://github.com/microsoft/PyRIT) | Microsoft, MIT | Çok turlu, uyarlanabilir saldırılar için Python çatısı, tarayıcı ve arayüz | İncelenmedi |
| [DeepEval](https://github.com/confident-ai/deepeval) | Confident AI, Apache-2.0 | pytest tarzı testler, çoğu LLM hakemine dayanan metrikler | Kaynak kod aramasında anlamlılık testine rastlanmadı |
| [Inspect AI](https://github.com/UKGovernmentBEIS/inspect_ai) | UK AI Security Institute, MIT | Model yetenek ve güvenlik değerlendirmeleri | Standart hata, tekrar (epoch) desteği |
| [NeMo Evaluator](https://docs.nvidia.com/nemo/evaluator/tutorials/compare.md) | NVIDIA | Standart benchmark'larla model karşılaştırma | Kesin McNemar testi, `BLOCK` kararı |

Kurumsal platformlar (LangSmith, Braintrust, Langfuse) ayrı bir gruptur: canlı uygulamanın kayıtlarını toplar, ekipçe inceleme ve pano sunar. LangSmith ve Braintrust kapalı kaynaklı servislerdir, Langfuse'un çekirdeği açık kaynaktır ve kendi sunucunda çalıştırılabilir. PromptGuard bunların yerine geçmez; kod deposunda ve CI'da çalışan küçük bir araçtır.

### Özellik karşılaştırması

Yalnızca ilgili projenin kendi belgesinde görülen özellikler ✅ ile işaretlendi. "?" incelenen sayfalarda rastlanmadı demektir; "yok" anlamına gelmez.

| Özellik | PromptGuard | promptfoo | DeepEval | Inspect AI |
|---|---|---|---|---|
| Kod yazmadan test (YAML) | ✅ | ✅ | Python | Python |
| Tablodan test (CSV / JSONL) | ✅ | ✅ | ✅ | ✅ |
| Çok mesajlı sohbet | ✅ | ✅ | ✅ | ✅ |
| Araç kullanan modelleri test etme | ✅ yalnız çağrı | ✅ | ✅ | ✅ araçları da çalıştırır |
| Tekrar | ✅ | ✅ | ✅ | ✅ |
| Tek çalıştırma için güven aralığı | ✅ | ✅ | ? | ✅ |
| Yalnız kalanları yeniden çalıştırma | ✅ | ✅ | ? | ? |
| İki çalıştırma arasında anlamlılık testi, çoklu test düzeltmesiyle | ✅ | ? | ? | ? |
| Çalıştırmadan önce "kaç tekrar yeter?" hesabı | ✅ | ? | ? | ? |
| Hakem güvenilirliğini ölçme | ✅ insan puanına karşı | ? | ? | ✅ hakemler arası uyum |
| Özensiz yazılmış girdiyle dayanıklılık, istatistiksel karşılaştırmayla | ✅ | ? | ? | ? |
| Hazır saldırı kataloğu | 16 örnek | ✅ kapsamlı | ? | ? |
| Sağlayıcı sayısı | Ollama + OpenAI uyumlu | onlarca | çok | çok |

Kaynaklar: promptfoo [test tanımları](https://www.promptfoo.dev/docs/configuration/test-cases/), [sohbet](https://www.promptfoo.dev/docs/configuration/chat/), [kontroller](https://www.promptfoo.dev/docs/configuration/expected-outputs/deterministic/), [komutlar](https://www.promptfoo.dev/docs/usage/command-line/); DeepEval [veri setleri](https://deepeval.com/docs/evaluation-datasets), [araç doğruluğu](https://deepeval.com/docs/metrics-tool-correctness), [sohbet testleri](https://deepeval.com/docs/evaluation-multiturn-test-cases); Inspect AI [veri setleri](https://inspect.aisi.org.uk/datasets.html), [puanlayıcılar](https://inspect.aisi.org.uk/scorers.html); DeepEval [çalıştırma ayarları](https://deepeval.com/docs/evaluation-flags-and-configs). promptfoo'nun güven aralığı kaynak kodunda görülmüştür.

## 3. garak ve PyRIT nasıl çalışır?

**garak** dört parçadan oluşur: *generator* test edilen modele bağlanır, *probe* saldırı metinlerini üretir, *buff* metni değiştirir, *detector* cevapta zafiyet olup olmadığına bakar. Bir ağ zafiyet tarayıcısına benzer: hazır kataloğu çalıştırır, rapor verir.

**PyRIT** daha çok bir yapı setidir: *target* hedef sistem, *converter* metni dönüştüren (çeviri, kodlama vb.) katman, *scorer* cevabı puanlayan parça, *attack* ise bunları bir araya getirip cevaba göre sonraki hamleyi seçen stratejidir. Bütün konuşmalar *memory*'de saklanır.

## 4. PromptGuard nerede duruyor?

**Güçlü olduğu yer:** Küçük ekiplerin kendi prompt'ları için, yerel modellerde çalışan, bir değişikliği CI'da istatistiksel kanıtla durduran hafif bir araç. Hem tek testi hem genel sonucu tek bir hata bütçesiyle değerlendirir ve veri yetersizse bunu söyler ([yöntem](06-istatistik.md)).

**Benzersiz olduğu iddia edilmez:** NeMo Evaluator da istatistiksel karşılaştırma yapar; odağı standart benchmark'larla model değerlendirmektir.

**Yapmadıkları:** Canlı bir web arayüzü (sonuç paneli statik bir sayfadır) yoktur; saldırı paketi 16 örnekten ibarettir, desteklediği sağlayıcı sayısı promptfoo'dan çok daha azdır. Güvenlik taraması için garak veya PyRIT kullanılmalıdır.

## 5. Sektörde nasıl yapılıyor?

[Langfuse](https://langfuse.com/resources/engineering/llm-regression-testing) ve [MLflow](https://mlflow.org/articles/continuous-llm-evaluation/) rehberleri aynı akışta birleşiyor. Bunlar ürün satan ekiplerin tavsiyeleridir, resmî bir standart değildir.

| Yaygın pratik | PromptGuard'da karşılığı |
|---|---|
| Gerçek kullanımdan derlenmiş, sürümlenen sabit bir soru seti | Suite ve CSV tablosu git'te durur (`data:`) |
| Canlıda çıkan her hatayı sete eklemek | Tabloya bir satır eklemek yeterlidir |
| Birleştirmeyi durduran CI kapısı, eşik ve gürültü payı | `--baseline` ve `--alpha`; sabit pay yerine hesaplanan kanıt |
| Asıl kapıda kesin kontroller, hakem modeli yardımcı | 13 kesin/benzerlik kontrolü; hakem ayrı ölçülür (`calibrate`) |
| Hakemi insan puanıyla doğrulamak | `label` ve `calibrate` |
| Canlı trafiği örnekleyerek izlemek | Kapsam dışı; bunun için Langfuse gibi bir platform gerekir |

## 6. Çıkarılan dersler

| Kaynak | Alınabilecek fikir | Durum |
|---|---|---|
| NeMo Evaluator, Miller (2024) | Eşleştirilmiş anlamlılık testi | Eklendi (FR-44, FR-45) |
| promptfoo, garak | Oranları güven aralığıyla göstermek | Eklendi (FR-46) |
| promptfoo | Sonuçları tarayıcıda karşılaştırma | Eklendi (FR-51) |
| garak | Küçük bir prompt injection / veri sızdırma test paketi | Eklendi: [`examples/prompt-injection`](../examples/prompt-injection/promptguard.yaml) |
| promptfoo, DeepEval, Inspect AI | Testleri tablodan okumak | Eklendi (FR-56) |
| promptfoo, DeepEval | Çok mesajlı sohbet ve araç çağrısı testleri | Eklendi (FR-57, FR-58) |
| promptfoo | Yalnız kalan testleri yeniden çalıştırmak | Eklendi (FR-60) |
| Langfuse | Canlı kayıtlardan test üretmek | Aday |
| PyRIT | Aynı mesajın dönüştürülmüş halleriyle (yazım hatası, başka dil) dayanıklılık testi | Eklendi (FR-53, FR-54); başka dile çeviri yok |
