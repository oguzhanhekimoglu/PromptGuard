# İstatistiksel Regresyon Kararı

Bu belge `--alpha` seçeneğinin neden var olduğunu, nasıl çalıştığını ve ne kadar güvenilir olduğunu anlatır.

## 1. Sorun: düşüş gerçek mi, şans mı?

LLM'ler aynı soruya farklı cevap verebilir. Hiçbir şey değişmeden iki kez çalıştırılan bir testin sonucu 10/10'dan 9/10'a düşebilir. "Her düşüş hatadır" kuralı bu yüzden sürekli yanlış alarm verir; ekip bir süre sonra kırmızı sonuçları önemsemez. Sabit bir tolerans da çözüm değildir: ne kadarının şansla açıklanabileceği tekrar sayısına bağlıdır.

## 2. Yöntem

`--alpha 0.05` ile iki ayrı soru sorulur:

| Soru | Veri | Test |
|---|---|---|
| **Tek bir test** bozuldu mu? | O testin tekrarları | Fisher'in kesin testi (tek yönlü) |
| **Model / prompt genelde** kötüleşti mi? | Testlerin geçme oranlarındaki farklar | Eşleştirilmiş işaret değiştirme (permütasyon) testi |

- **Neden kesin testler?** Suite'ler küçüktür (onlarca test, birkaç tekrar). Normal dağılım yaklaşımı bu boyutta güvenilir değildir; kesin testler olasılığı sayarak bulur ve ek kütüphane gerektirmez.
- **Çoklu test düzeltmesi:** 100 teste ayrı ayrı bakılırsa birkaçı şansla "anlamlı" çıkar. p değerleri Holm yöntemiyle düzeltilir, iki soru da aynı hata bütçesini paylaşır. Sonuç: hiçbir şey değişmediyse, karşılaştırmanın **herhangi bir** regresyon bildirme olasılığı en fazla `alpha`'dır.
- **Kanıt yetersizse söylenir:** Anlamlı olmayan değişiklikler `INCONCLUSIVE` (belirsiz) olarak gösterilir. Tekrar sayısı bir testin bozulduğunu kanıtlamaya hiçbir koşulda yetmiyorsa rapor gereken sayıyı yazar.
- **Sıcaklık 0:** Tekrarlar aynı cevabın kopyasıdır, yeni kanıt değildir. Bu testler tek başına karar verdirmez, yalnızca genel teste katılır.
- **Seed:** Suite'te sabit `seed` varsa her tekrar `seed + deneme numarası` ile gönderilir. Önceden bütün tekrarlar aynı seed'i kullanıyordu; sonuç tekrarlanabilirdi ama denemeler bağımsız değildi.
- **Yeniden yazılmış girdiler (`vary`):** Bir sorunun Türkçe karaktersiz ya da yazım hatalı kopyaları birlikte iyileşip bozulur, yani bağımsız kanıt değildir. Varyant testi ve `rank`, bir soruyu bütün kopyalarının ortalamasıyla **bir kez** sayar.

Raporlardaki varyant geçme oranları ayrıca %95 **Wilson güven aralığı** ile verilir: 6/6 sonucu "%100" değil, "%61-100" demektir.

## 3. Yöntem sözünü tutuyor mu?

[`scripts/simulate_gate.py`](../scripts/simulate_gate.py) gerçek başarı oranları bilinen yapay çalıştırmalar üretir ve ürünün kendi `compare()` fonksiyonuna sorar. 2.000 deneme, 20 test, 10 tekrar, gerçek oranlar %70-100. Tablo, build'in durdurulma oranını gösterir:

| Gerçek durum | Her düşüş | `--tolerance 0.2` | `--alpha 0.05` |
|---|---:|---:|---:|
| Hiçbir şey değişmedi (yanlış alarm) | %100,0 | %67,8 | **%1,4** |
| Her test 10 puan kötüleşti | %100,0 | %98,4 | %64,8 |
| Her test 20 puan kötüleşti | %100,0 | %100,0 | **%99,6** |
| Tek test tamamen bozuldu | %100,0 | %100,0 | %77,7 |

**Bedeli:** Yöntem küçük düşüşlerin bir kısmını kaçırır; 10 puanlık genel düşüşte yaklaşık üçte birini. Daha çok test ve tekrar bu payı azaltır. Diğer iki kuralın yüksek yakalama oranı ise yanıltıcıdır, çünkü değişmeyen bir prompt'ta da build'i durdururlar.

## 4. Gerçek model deneyi

[`examples/prompt-regression`](../examples/prompt-regression/before.yaml): 12 destek mesajı, `llama3.2` (3B), sıcaklık 0,7. Kategorileri açıklayan prompt, yalnızca kategori adlarını sayan kısa bir prompt'la değiştirildi.

| | 10 tekrar | 40 tekrar (yeni seed'ler) |
|---|---|---|
| Ortalama geçme oranı | %57 → %61 | %59 → %63 |
| Genel karar | belirsiz (p = 0,703) | belirsiz (p = 0,750) |
| "locked out" testi | %80 → %20, belirsiz (p = 0,276) | %95 → %5, **regresyon** (p < 0,001) |
| Anlamlı iyileşen testler | 1 | 3 |

- Ortalama yükseldiği halde bir müşteri sorusu neredeyse tamamen bozuldu: hesabı kilitlenen kullanıcı artık `account` yerine `technical` kategorisine gidiyor. Yalnız ortalamaya bakan bir ölçüm bunu göstermez.
- 10 tekrar bu düşüşü kanıtlamaya yetmedi; araç yanlış bir kesinlik yerine "belirsiz" dedi. İkinci ölçüm ilk veriye ekleme yapılarak değil, yeni seed'lerle baştan yapıldı.
- Aynı prompt 10 tekrarla ikinci kez çalıştırıldığında regresyon bildirilmedi.

## 5. Kaç tekrar yeter?

Yanlış alarmı azaltmanın bedeli, küçük bir ölçümün gerçek düşüşleri de kaçırmasıdır. `promptguard plan` bunu model çağırmadan önce hesaplar: hangi `repeat` değeri, hangi düşüşü beş denemenin dördünde kanıtlar? Aşağıdaki tablo `examples/prompt-regression` içindir (12 test, tek model, başlangıç başarısı %90):

| Tekrar | İstek | Tek testte | Bütün testlerde aynı anda |
|---:|---:|---:|---:|
| 5 | 60 | tam bozulma bile kanıtlanamaz | 20 puan |
| 10 | 120 | 84 puan | 14 puan |
| 20 | 240 | 58 puan | 9 puan |
| 40 | 480 | 38 puan | 7 puan |

- **Tek test** sütunu kesindir: bütün olası sonuçlar sayılır. En katı düzeltme (Bonferroni) kullanıldığı için gerçek güç biraz daha yüksek olabilir.
- **Bütün testler** sütunu normal yaklaşımdır; testler bunu simülasyonla karşılaştırır (fark en fazla 10 puan). Düşüşün her testte aynı olduğunu varsayar.

## 6. Sınırlar

- Genel test, testlerin gerçek kullanımı temsil ettiğini varsayar. Birbirine çok benzeyen testler kanıtı olduğundan güçlü gösterir.
- İki çalıştırmanın tekrar sayıları farklıysa genel p değeri yaklaşıktır; rapor uyarır.
- Sıcaklık 0 yalnızca `temperature: 0` seçeneğinden anlaşılır. 0.2.0 ve öncesinde kaydedilen sonuçlarda bu bilgi yoktur.
- "Belirsiz", "kalite aynı" demek değildir; elde yeterli kanıt olmadığını söyler.
- Aynı veriye bakıp anlamlı çıkana kadar tekrar eklemek garantiyi bozar. Tekrar sayısı baştan seçilmelidir (`promptguard plan`).

## Kaynaklar

- E. Miller, [Adding Error Bars to Evals](https://arxiv.org/abs/2411.00640), 2024: soru düzeyinde eşleştirilmiş karşılaştırma önerisi.
- R. A. Fisher, *The Design of Experiments*, 1935: kesin test ve işaret değiştirme testi.
- S. Holm, *A Simple Sequentially Rejective Multiple Test Procedure*, 1979.
- E. B. Wilson, *Probable Inference, the Law of Succession, and Statistical Inference*, 1927.
