# Deney: Yerel Modeller Türkçe Görevlerde Ne Kadar İyi?

Tarih: 24.12.2026. İki soru soruldu:

1. Türkçe müşteri metinleriyle çalışacak bir uygulamada hangi yerel model yeterli?
2. Modele verilen **talimat** Türkçe mi, İngilizce mi olmalı?

## 1. Kısa cevap

- **En yüksek puanı `gemma3:12b` aldı (%94).** Ancak bu testle `qwen2.5:14b` (%90) ve `qwen3-vl:8b-instruct` (%85) ile arasındaki fark şansla açıklanabilir; "en iyi model budur" denemez.
- **3B ve daha küçük modeller bu görevler için yetersiz kaldı** (en fazla %34).
- **İlk bakışta İngilizce talimat daha iyi göründü, ama bu fark dile mal edilemez.** Aynı Türkçe talimat, cevap biçimi açıkça söylenerek yeniden yazılınca sınıflandırma ve duygu testlerinde `qwen3-vl:4b-instruct` %29'dan %94'e, `llama3.1:8b` %31'den %84'e çıktı.

Pratik sonuç: talimatı İngilizceye çevirmeden önce, beklenen cevabı açıkça yazmayı deneyin.

## 2. Kurulum

| | |
|---|---|
| Test | 40 soru, 5 görev, her biri 8 soru: talep sınıflandırma, duygu (ironi ve olumsuzlama dahil), tutar ve tarih çıkarma, belgeye bağlı cevap (yarısının cevabı metinde yok), dil bilgisi |
| Model | 7 yerel model, Ollama'daki varsayılan nicemleme ile |
| Talimat | Türkçe ve İngilizce; soru metni her zaman Türkçe |
| Tekrar | Her soru 5 kez, sıcaklık 0,7: toplam 2.800 cevap |
| Puanlama | Sabit doğru cevap (regex ve JSON Schema). Hakem model **kullanılmadı** |
| Donanım | RTX 4070 Laptop, 8 GB |

Dosyalar: [test takımı](../examples/turkish-benchmark/promptguard.yaml), [bütün cevaplar](kanitlar/turkce-deney.json), [ek ölçümün cevapları](kanitlar/turkce-deney-ek.json).

```console
promptguard run examples/turkish-benchmark/promptguard.yaml -o result.json
promptguard rank result.json
uv run python scripts/analyse_turkish.py docs/kanitlar/turkce-deney.json docs/kanitlar/turkce-deney-ek.json
```

## 3. Sonuçlar

Doğru cevap oranı. TR / EN talimatın dilidir.

|Varyant|Sınıflandırma|Duygu|Bilgi çıkarma|Belgeden cevap|Dil bilgisi|Toplam|Medyan süre|
|---|---|---|---|---|---|---|---|
|gemma3:12b / EN|88%|100%|100%|88%|98%|94%|0,5 s|
|gemma3:12b / TR|88%|100%|100%|88%|88%|92%|0,5 s|
|qwen2.5:14b / EN|100%|100%|100%|100%|50%|90%|0,3 s|
|qwen3-vl:8b-instruct / EN|100%|100%|100%|88%|38%|85%|0,2 s|
|qwen2.5:14b / TR|52%|100%|100%|100%|50%|80%|0,4 s|
|qwen3-vl:8b-instruct / TR|75%|100%|100%|88%|25%|78%|0,2 s|
|llama3.1:8b / EN|68%|82%|58%|100%|50%|72%|0,1 s|
|qwen3-vl:4b-instruct / EN|88%|100%|0%|88%|32%|62%|0,1 s|
|llama3.1:8b / TR|28%|35%|88%|85%|55%|58%|0,1 s|
|qwen3-vl:4b-instruct / TR|50%|8%|75%|100%|42%|55%|0,1 s|
|llama3.2 / EN|68%|0%|0%|75%|25%|34%|0,1 s|
|llama3.2:1b / EN|0%|48%|25%|52%|0%|25%|0,1 s|
|llama3.2 / TR|10%|0%|10%|62%|20%|20%|0,1 s|
|llama3.2:1b / TR|0%|0%|10%|22%|0%|6%|0,2 s|

Bu makinede medyan süre bütün modellerde yarım saniye veya altındaydı. Ölçüm sırasında bilgisayarda başka işler de çalıştığı için süreler yaklaşıktır.

`promptguard rank` 91 çiftin tamamını düzeltmeyle test eder. İlk sıradaki `gemma3:12b / EN` ile ilk yedi varyant arasındaki farklar şansla açıklanabilir; sekizinci sıradan itibaren fark anlamlıdır (p = 0,016 ve altı).

Dikkat çeken hatalar:

- **i / İ:** `qwen` modelleri "istiridye" kelimesini `ISTIRIDYE` diye büyüttü. `llama3.1:8b` ve `gemma3:12b` doğru yazdı.
- **Ünlü düşmesi:** "burnum" yerine çoğu model "burunum" yazdı; `gemma3:12b` İngilizce talimatla 5 denemenin 4'ünde, `llama3.1:8b` Türkçe talimatla 1'inde bildi, diğerleri hiç bilemedi.
- **"cimri" kelimesinin zıddı:** Yalnızca `gemma3:12b` düzenli olarak "cömert" dedi. Diğerleri "verimli", "liberal", "zengin" gibi kelimeler üretti.
- **Tarih biçimi:** `qwen3-vl:4b-instruct` tutarların çoğunu doğru okudu, ama İngilizce talimatta tarihi istenen `YYYY-MM-DD` yerine `30-06-2026` yazdığı için bilgi çıkarmada %0 aldı.
- **Bozuk kelime:** Aynı model Türkçe talimatta "olumsuz" yerine "Oluşuz" yazdı; duygu testindeki %8'in nedeni budur.

## 4. Fark dilden mi, talimatın yazılışından mı?

İngilizce talimat yedi modelin yedisinde de daha yüksek puan aldı, ama tek tek bakıldığında fark yalnızca birinde anlamlı:

|Model|Türkçe|İngilizce|p|
|---|---|---|---|
|llama3.2:1b|6%|25%|0,007|
|llama3.2|20%|34%|0,195|
|qwen3-vl:4b-instruct|55%|62%|1,000|
|llama3.1:8b|58%|72%|0,378|
|qwen3-vl:8b-instruct|78%|85%|0,750|
|gemma3:12b|92%|94%|1,000|
|qwen2.5:14b|80%|90%|0,500|

Cevaplar okununca başka nedenler ortaya çıktı. Sınıflandırmada Türkçe talimattaki liste şöyleydi:

```text
fatura - ödeme, fatura, iade parası
```

Birçok model yalnızca `fatura` yazması gerekirken satırı kopyaladı: `fatura - ödeme`. İngilizce talimatta açıklamalar başka dilde olduğu için etiket kendiliğinden ayrışıyordu. Duygu testinde ise bazı modeller etiketin yerine başka ya da bozuk kelime yazdı (`Oluşuz`, `Kötü`). Yani iki talimat yalnızca dil bakımından farklı değildi.

Bunu sınamak için aynı 16 soruya üçüncü bir talimat yazıldı: yine Türkçe, ama biçimi açıkça söylüyor ("cevabın tek kelime olsun").

- **tam:** cevap yalnızca doğru etiketten oluşuyor. Bir programın kullanabileceği cevap budur.
- **esnek:** fazladan metne izin var, cevapta geçen ilk etiket doğru.
- **p:** TR ile TR explicit arasındaki farkın düzeltilmiş p değeri ("tam" puanlarla).

|Model|TR: tam|TR explicit: tam|EN: tam|TR: esnek|TR explicit: esnek|EN: esnek|p|
|---|---|---|---|---|---|---|---|
|llama3.2:1b|0%|0%|24%|10%|10%|28%|1,000|
|llama3.2|5%|44%|34%|21%|74%|34%|0,039|
|qwen3-vl:4b-instruct|29%|94%|94%|49%|94%|100%|0,007|
|llama3.1:8b|31%|84%|75%|38%|84%|84%|0,007|
|qwen3-vl:8b-instruct|88%|100%|100%|92%|100%|100%|1,000|
|gemma3:12b|94%|100%|94%|94%|100%|94%|1,000|
|qwen2.5:14b|76%|100%|100%|94%|100%|100%|0,500|

Açık yazılan Türkçe talimat, en küçük model dışında hepsinde İngilizceye eşit veya daha yüksek çıktı. "Esnek" sütunlarındaki artış, sorunun yalnızca biçim olmadığını da gösteriyor: açık talimat bazı modellerde doğru etiketi bulmayı da kolaylaştırdı.

## 5. Sınırlar

- 40 soru azdır. %5-10'luk farkları kanıtlamaya yetmez; tablodaki yakın sıralar değişebilir.
- Üçüncü talimat, cevaplar **görüldükten sonra** ve aynı sorular için yazıldı. Gerçek kazanç yeni sorularda daha küçük olabilir.
- İngilizce talimat aynı şekilde iyileştirilmedi. Bu yüzden "Türkçe talimat daha iyidir" sonucu da çıkmaz; yalnızca ilk farkın dile mal edilemeyeceği gösterildi.
- Sorular bu deney için yazıldı ve ikinci bir kişi tarafından denetlenmedi. Sonuç, modellerin genel Türkçe başarısı değil, bu görevlerdeki başarısıdır.
- "tam" puan bilerek katıdır: doğru sonucu açıklamayla birlikte veren cevap da yanlış sayılır (`qwen3-vl:8b-instruct`, kargo hesabı sorusu).
