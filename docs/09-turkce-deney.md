# Deney: Yerel Modeller Türkçe Görevlerde Ne Kadar İyi?

Tarih: 24.12.2026, iki model 26.12.2026'da değiştirildi (bkz. Kurulum). İki soru soruldu:

1. Türkçe müşteri metinleriyle çalışacak bir uygulamada hangi yerel model yeterli?
2. Modele verilen **talimat** Türkçe mi, İngilizce mi olmalı?

## 1. Kısa cevap

- **En yüksek puanı `gemma3:12b` aldı (%94).** Ancak bu testle `qwen2.5:14b` (%90), `aya-expanse:8b` (%74), `qwen3:4b-instruct` (%72) ve `llama3.1:8b` (%72) ile arasındaki fark kanıtlanamadı; "en iyi model budur" denemez.
- **3B ve daha küçük modeller bu görevler için yetersiz kaldı** (40 soruda en fazla %34).
- **En çok kazandıran şey, beklenen cevabı açıkça yazmak oldu.** 24 yeni soruda yedi modelin ortalaması Türkçe talimatla %40'tan %73'e, İngilizce talimatla %69'dan %82'ye çıktı.
- **İngilizce talimat yine de önde.** İki dil de aynı açıklıkta yazıldığında fark 28 puandan 9 puana indi, ama kaybolmadı (p = 0,010). Farkın çoğu `llama` modellerinden geliyor; diğer dört modelde İngilizcenin üstünlüğü en fazla 7 puan.
- **Özensiz yazılmış mesajlar başarıyı biraz düşürüyor.** Türkçe karaktersiz, yazım hatalı veya noktalamasız mesajlarda altı modelin ortalaması yaklaşık 4 puan geriledi. `qwen2.5:14b` hiç etkilenmedi.

Pratik sonuç: önce beklenen cevabı açıkça yazın. Bir `llama` modeli kullanıyorsanız talimatı İngilizce yazmayı da deneyin.

## 2. Kurulum

| | |
|---|---|
| Test | 40 soru, 5 görev, her biri 8 soru: talep sınıflandırma, duygu (ironi ve olumsuzlama dahil), tutar ve tarih çıkarma, belgeye bağlı cevap (yarısının cevabı metinde yok), dil bilgisi |
| Model | 7 yerel model, Ollama'daki varsayılan nicemleme ile |
| Talimat | Türkçe ve İngilizce; soru metni her zaman Türkçe |
| Tekrar | Her soru 5 kez, sıcaklık 0,7: toplam 2.800 cevap (4, 5 ve 6. bölümlerdeki ek ölçümler hariç) |
| Puanlama | Sabit doğru cevap (regex ve JSON Schema). Hakem model **kullanılmadı** |
| Donanım | RTX 4070 Laptop, 8 GB |

**Model değişikliği.** İlk ölçümde `qwen3-vl:4b-instruct` ve `qwen3-vl:8b-instruct` vardı. Bunlar görüntü işleyen modellerdir ve salt metin testine uygun değildi. Yerlerine, sonuçları görülmeden seçilen iki metin modeli kondu: aynı aileden `qwen3:4b-instruct` ve Türkçeyi destekleyen çok dilli `aya-expanse:8b`. İkisi aynı sorular, ayarlar ve seed değerleriyle ölçüldü; diğer beş modelin cevapları ilk ölçümdendir. Ana bulguların yönü değişmedi. `aya-expanse` lisansı ticari kullanıma izin vermez.

Dosyalar: [test takımı](../examples/turkish-benchmark/promptguard.yaml), [bütün cevaplar](kanitlar/turkce-deney.json), [ek ölçümün cevapları](kanitlar/turkce-deney-ek.json), [doğrulamanın cevapları](kanitlar/turkce-deney-dogrulama.json), [dayanıklılık cevapları](kanitlar/turkce-deney-dayaniklilik.json).

```console
promptguard run examples/turkish-benchmark/promptguard.yaml -o result.json
promptguard rank result.json
uv run python scripts/analyse_turkish.py docs/kanitlar/turkce-deney.json docs/kanitlar/turkce-deney-ek.json docs/kanitlar/turkce-deney-dogrulama.json
```

## 3. Sonuçlar

Doğru cevap oranı. TR / EN talimatın dilidir.

|Varyant|Sınıflandırma|Duygu|Bilgi çıkarma|Belgeden cevap|Dil bilgisi|Toplam|Medyan süre|
|---|---|---|---|---|---|---|---|
|gemma3:12b / EN|88%|100%|100%|88%|98%|94%|0,5 s|
|gemma3:12b / TR|88%|100%|100%|88%|88%|92%|0,5 s|
|qwen2.5:14b / EN|100%|100%|100%|100%|50%|90%|0,3 s|
|qwen2.5:14b / TR|52%|100%|100%|100%|50%|80%|0,4 s|
|aya-expanse:8b / EN|62%|88%|92%|50%|75%|74%|0,1 s|
|qwen3:4b-instruct / EN|100%|88%|62%|88%|25%|72%|0,1 s|
|llama3.1:8b / EN|68%|82%|58%|100%|50%|72%|0,1 s|
|qwen3:4b-instruct / TR|88%|38%|57%|88%|25%|59%|0,1 s|
|llama3.1:8b / TR|28%|35%|88%|85%|55%|58%|0,1 s|
|aya-expanse:8b / TR|0%|25%|100%|50%|78%|51%|0,8 s|
|llama3.2 / EN|68%|0%|0%|75%|25%|34%|0,1 s|
|llama3.2:1b / EN|0%|48%|25%|52%|0%|25%|0,1 s|
|llama3.2 / TR|10%|0%|10%|62%|20%|20%|0,1 s|
|llama3.2:1b / TR|0%|0%|10%|22%|0%|6%|0,2 s|

Bu makinede medyan süre bütün modellerde bir saniyenin altındaydı. Ölçüm sırasında bilgisayarda başka işler de çalıştığı için süreler yaklaşıktır.

`promptguard rank` 91 çiftin tamamını düzeltmeyle test eder. İlk sıradaki `gemma3:12b / EN` ile ilk yedi varyant arasındaki farklar şansla açıklanabilir; sekizinci sıradan itibaren fark anlamlıdır (p = 0,004 ve altı).

Dikkat çeken hatalar:

- **i / İ:** `qwen` modelleri "istiridye" kelimesini `ISTIRIDYE` diye büyüttü. `llama3.1:8b`, `aya-expanse:8b` ve `gemma3:12b` doğru yazdı.
- **Ünlü düşmesi:** "burnum" yerine çoğu model "burunum" yazdı; `gemma3:12b` İngilizce talimatla 5 denemenin 4'ünde, `llama3.1:8b` Türkçe talimatla 1'inde bildi, diğerleri hiç bilemedi.
- **"cimri" kelimesinin zıddı:** `gemma3:12b` her denemede, `aya-expanse:8b` 10 denemenin 7'sinde "cömert" dedi. Diğerleri "liberal", "zengin", "sahipsiz" gibi kelimeler üretti.
- **Sayı ve tarih biçimi:** `qwen3:4b-instruct` Türkçe talimatta tutarı `7,05` diye virgülle yazıp JSON'u bozdu, İngilizce talimatta ise bazı tarihleri istenen `YYYY-MM-DD` yerine `03-08-2026` yazdı.
- **Yanlış etiket:** Aynı model Türkçe talimatta "olumsuz" yerine "Olmaz." yazdı; duygu testindeki %38'in nedeni budur.
- **Uzun cevap:** `aya-expanse:8b` Türkçe talimatta tek kelime yerine açıklama yazdı ("Bu talep **hesap** kategorisine girer..."). Doğru sınıfı çoğunlukla bildiği hâlde sınıflandırmadan %0 aldı.

## 4. Fark dilden mi, talimatın yazılışından mı?

İngilizce talimat yedi modelin yedisinde de daha yüksek puan aldı, ama tek tek bakıldığında fark yalnızca ikisinde anlamlı:

|Model|Türkçe|İngilizce|p|
|---|---|---|---|
|llama3.2:1b|6%|25%|0,007|
|llama3.2|20%|34%|0,162|
|qwen3:4b-instruct|59%|72%|0,328|
|llama3.1:8b|58%|72%|0,303|
|aya-expanse:8b|51%|74%|0,015|
|gemma3:12b|92%|94%|1,000|
|qwen2.5:14b|80%|90%|0,328|

Cevaplar okununca başka nedenler ortaya çıktı. Sınıflandırmada Türkçe talimattaki liste şöyleydi:

```text
fatura - ödeme, fatura, iade parası
```

Birçok model yalnızca `fatura` yazması gerekirken satırı kopyaladı: `fatura - ödeme`. İngilizce talimatta açıklamalar başka dilde olduğu için etiket kendiliğinden ayrışıyordu. Duygu testinde ise bazı modeller etiketin yerine başka bir kelime yazdı (`Olmaz`, `Kötü`). Yani iki talimat yalnızca dil bakımından farklı değildi.

Bunu sınamak için aynı 16 soruya üçüncü bir talimat yazıldı: yine Türkçe, ama biçimi açıkça söylüyor ("cevabın tek kelime olsun").

- **tam:** cevap yalnızca doğru etiketten oluşuyor. Bir programın kullanabileceği cevap budur.
- **esnek:** fazladan metne izin var, cevapta geçen ilk etiket doğru.
- **p:** TR ile TR explicit arasındaki farkın düzeltilmiş p değeri ("tam" puanlarla).

|Model|TR: tam|TR explicit: tam|EN: tam|TR: esnek|TR explicit: esnek|EN: esnek|p|
|---|---|---|---|---|---|---|---|
|llama3.2:1b|0%|0%|24%|10%|10%|28%|1,000|
|llama3.2|5%|44%|34%|21%|74%|34%|0,039|
|qwen3:4b-instruct|62%|94%|94%|62%|94%|94%|0,250|
|llama3.1:8b|31%|84%|75%|38%|84%|84%|0,007|
|aya-expanse:8b|12%|94%|75%|88%|94%|88%|<0,001|
|gemma3:12b|94%|100%|94%|94%|100%|94%|1,000|
|qwen2.5:14b|76%|100%|100%|94%|100%|100%|0,375|

Açık yazılan Türkçe talimat, en küçük model dışında hepsinde İngilizceye eşit veya daha yüksek çıktı. "Esnek" sütunlarındaki artış, sorunun yalnızca biçim olmadığını da gösteriyor: açık talimat bazı modellerde doğru etiketi bulmayı da kolaylaştırdı.

Bu ölçümün iki zayıf noktası vardı: yeni talimat, cevaplar görüldükten sonra **aynı sorular** için yazılmıştı ve İngilizce talimat aynı şekilde iyileştirilmemişti. Bu yüzden bir doğrulama yapıldı.

## 5. Doğrulama: yeni sorular, iki dilde de açık talimat

24 yeni soru yazıldı ve dört talimat (kısa / açık × Türkçe / İngilizce) yedi modelde denendi: 3.360 cevap. Sorular ve yapılacak dört test, ilk çalıştırmadan önce [`confirm.yaml`](../examples/turkish-benchmark/confirm.yaml) dosyasında commit edildi. Kanıt birimi sorudur: her sorunun puanı yedi modelin ortalamasıdır.

|Model|TR kısa|TR açık|EN kısa|EN açık|
|---|---|---|---|---|
|llama3.2:1b|0%|0%|10%|15%|
|llama3.2|2%|48%|42%|72%|
|qwen3:4b-instruct|71%|97%|90%|94%|
|llama3.1:8b|27%|75%|63%|92%|
|aya-expanse:8b|7%|100%|79%|100%|
|gemma3:12b|92%|93%|97%|100%|
|qwen2.5:14b|86%|100%|100%|100%|
|**Ortalama**|**40%**|**73%**|**69%**|**82%**|

|Soru|Karşılaştırma|Fark (puan)|p|
|---|---|---|---|
|Dil, kısa talimat|TR → EN|+28|<0,001|
|Dil, açık talimat|TR → EN|+9|0,010|
|Yazılış, Türkçe|kısa → açık|+33|<0,001|
|Yazılış, İngilizce|kısa → açık|+13|<0,001|

Doğrulama ilk izlenimi hem destekledi hem düzeltti. Açık yazmanın kazancı yeni sorularda da görüldü. Ancak 4. bölümdeki tabloya bakıp "açık yazınca dil farkı kalmıyor" demek yanlış olurdu: İngilizce talimat da açık yazılınca yeniden öne geçti.

## 6. Müşteri özensiz yazarsa

Gerçek müşteriler "şifremi" yerine "sifremi" yazar. `vary` özelliği 40 etiket sorusunun her birini üç şekilde yeniden yazdı ve altı modele sordu (4.800 cevap, açık İngilizce talimat). `llama3.2:1b` düşük puanı nedeniyle dışarıda bırakıldı. Takım: [`robustness.yaml`](../examples/turkish-benchmark/robustness.yaml).

|Model|Orijinal|Türkçe karaktersiz|Yazım hatalı|Noktalamasız|
|---|---|---|---|---|
|llama3.2|72%|62%|62%|67%|
|qwen3:4b-instruct|94%|86%|92%|88%|
|llama3.1:8b|88%|84%|82%|84%|
|aya-expanse:8b|97%|90%|98%|95%|
|gemma3:12b|97%|100%|94%|93%|
|qwen2.5:14b|100%|100%|100%|100%|
|**Ortalama**|**91%**|**87%**|**88%**|**88%**|

**Hiçbir modelin düşüşü tek başına kanıtlanamadı** (18 satırda en küçük p = 0,107). Ortalamaya bakan ek bir testte üç düşüş de anlamlı: Türkçe karaktersiz p = 0,004, yazım hatalı p = 0,003, noktalamasız p = 0,009. Bu ek test sonuçlar görüldükten sonra yapıldı; kanıt değil, işaret sayılmalıdır.

Ortalama küçük görünse de bazı sorular tamamen bozuldu. Şu mesajlar orijinalinde 5'te 5 doğru bilindi, bu hâllerinde ise 5 denemenin 5'inde "olumlu" sayıldı:

- `Parami cope atmisim.` (`qwen3:4b-instruct` ve `aya-expanse:8b`)
- `Ucuz ama isimi gormedi.` (`qwen3:4b-instruct`)
- `Destek ekibi super, sadece dort gundur cevap vermiyorlar.` (`aya-expanse:8b`)

## 7. Sınırlar

- 40 soru azdır. %5-10'luk farkları kanıtlamaya yetmez; tablodaki yakın sıralar değişebilir.
- Dil ve yazılış sonuçları yalnızca sınıflandırma ve duygu görevleri için doğrulandı. Her dil ve yazılış için tek bir talimat denendi; başka bir cümleyle fark değişebilir.
- Doğrulama planı ilk yedi model için yazılmıştı. Aynı dört test, iki model değiştikten sonra yeniden hesaplandı.
- Doğrulamadaki p değerleri bu yedi model için, soruların değişkenliğini hesaba katar; başka modellere genellenemez.
- Sorular bu deney için yazıldı ve ikinci bir kişi tarafından denetlenmedi. Sonuç, modellerin genel Türkçe başarısı değil, bu görevlerdeki başarısıdır.
- "tam" puan bilerek katıdır: doğru sonucu açıklamayla birlikte veren cevap da yanlış sayılır (`aya-expanse:8b`, Türkçe kısa talimat).
