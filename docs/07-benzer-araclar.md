# Benzer Araçlar ve PromptGuard'ın Yeri

İnceleme tarihi: 24.12.2026. Bilgiler projelerin kendi belge ve kaynak kodlarından alınmıştır; bu araçlar hızlı değişir.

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

## 3. garak ve PyRIT nasıl çalışır?

**garak** dört parçadan oluşur: *generator* test edilen modele bağlanır, *probe* saldırı metinlerini üretir, *buff* metni değiştirir, *detector* cevapta zafiyet olup olmadığına bakar. Bir ağ zafiyet tarayıcısına benzer: hazır kataloğu çalıştırır, rapor verir.

**PyRIT** daha çok bir yapı setidir: *target* hedef sistem, *converter* metni dönüştüren (çeviri, kodlama vb.) katman, *scorer* cevabı puanlayan parça, *attack* ise bunları bir araya getirip cevaba göre sonraki hamleyi seçen stratejidir. Bütün konuşmalar *memory*'de saklanır.

## 4. PromptGuard nerede duruyor?

**Güçlü olduğu yer:** Küçük ekiplerin kendi prompt'ları için, yerel modellerde çalışan, bir değişikliği CI'da istatistiksel kanıtla durduran hafif bir araç. Hem tek testi hem genel sonucu tek bir hata bütçesiyle değerlendirir ve veri yetersizse bunu söyler ([yöntem](06-istatistik.md)).

**Benzersiz olduğu iddia edilmez:** NeMo Evaluator da istatistiksel karşılaştırma yapar; odağı standart benchmark'larla model değerlendirmektir.

**Yapmadıkları:** Canlı bir web arayüzü (sonuç paneli statik bir sayfadır) ve hazır saldırı kataloğu yoktur, desteklediği sağlayıcı sayısı promptfoo'dan çok daha azdır. Güvenlik taraması için garak veya PyRIT kullanılmalıdır.

## 5. Çıkarılan dersler

| Kaynak | Alınabilecek fikir | Durum |
|---|---|---|
| NeMo Evaluator, Miller (2024) | Eşleştirilmiş anlamlılık testi | Eklendi (FR-44, FR-45) |
| promptfoo, garak | Oranları güven aralığıyla göstermek | Eklendi (FR-46) |
| promptfoo | Sonuçları tarayıcıda karşılaştırma | Eklendi (FR-51) |
| garak | Küçük bir prompt injection / veri sızdırma test paketi | Aday |
| PyRIT | Aynı mesajın dönüştürülmüş halleriyle (yazım hatası, başka dil) dayanıklılık testi | Eklendi (FR-53, FR-54); başka dile çeviri yok |
