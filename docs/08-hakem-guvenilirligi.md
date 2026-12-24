# Hakem Modelin Güvenilirliği

`judge` kontrolünde bir modelin cevabını başka bir model 1-5 arası puanlar. Bu belge, o puana ne kadar güvenilebileceğinin nasıl ölçüldüğünü anlatır.

## 1. Sorun

Hakem de bir yapay zekâ modelidir; fazla cömert olabilir, uydurma bilgiyi fark etmeyebilir ya da her cevaba aynı puanı verebilir. Hakemi ölçmeden `judge` sonucuna güvenmek, ayarı bilinmeyen bir teraziyle tartmaya benzer.

## 2. Yöntem

1. Bir insan cevapları puanlar: `promptguard label answers.yaml`
2. Aynı cevapları hakem adayları puanlar ve sonuçlar karşılaştırılır: `promptguard calibrate answers.yaml -m model-a -m model-b`

Ölçümün adil olması için alınan önlemler:

- İnsan ve hakem **aynı metni** görür: soru, doğru bilgi, puan açıklamaları ve cevap.
- Cevaplar karışık sırada gelir; hangi modelin yazdığı ve hakemin ne dediği gösterilmez.
- Hakemin geçersiz yanıtları gizlenmez, `lost` sütununda sayılır.

| Ölçü | Anlamı |
|---|---|
| **kappa** | Ağırlıklı Cohen kappa. 1 = insanla aynı, 0 = şans düzeyi. 2 puanlık hata, 1 puanlık hatadan dört kat ağırdır |
| 95% CI | Kappa'nın bootstrap güven aralığı |
| same / +/-1 | Aynı puanı verme ve en fazla 1 puan şaşma oranı |
| bias | Hakem eksi insan. Pozitifse hakem fazla cömerttir |
| wrong pass / wrong fail | İnsanın reddettiğini geçirme / kabul ettiğini reddetme sayısı |

**Neden yalnızca "aynı puan oranı" değil?** Cevapların çoğu iyiyse her şeye 5 veren bir hakem yüksek oran alır, ama hiçbir hatayı yakalayamaz. Kappa böyle bir hakeme 0 verir.

`--min-kappa` (varsayılan 0,6) altında kalan hakem `LOW` olarak işaretlenir ve komut 1 koduyla çıkar. 0,6 yaygın bir pratik eşiktir, evrensel bir kural değildir.

## 3. Veri seti

[`examples/judge-calibration`](../examples/judge-calibration/answers.yaml): bir internet mağazası için 10 soru, dört yerel modelden toplam 40 Türkçe cevap. Modellerden birine mağaza bilgisi verilmedi; böylece sette doğru, eksik, uydurma ve bozuk cevaplar bir arada bulunur. Bir cevaptaki uydurma telefon numarası sıfırlarla değiştirildi, diğer cevaplara dokunulmadı.

## 4. Sonuçlar

İnsan puanlaması henüz yapılmadı; hakem karşılaştırması puanlama tamamlandığında buraya eklenecektir.

## 5. Sınırlar

- Tek bir kişinin puanı mutlak doğru değildir. Birden çok kişi `--labels` ile ayrı dosyalara puan verebilir.
- 40 cevapla güven aralığı geniştir; birbirine yakın iki hakem ayırt edilemeyebilir.
- Sonuç bu göreve ve Türkçeye özgüdür; başka bir görev için o görevin cevaplarıyla ölçüm yapılmalıdır.
- Bir cevap değiştirilirse eski puanı geçersiz olur; araç bunu algılamaz, yeni bir `id` verilmelidir.

## Kaynaklar

- J. Cohen, *Weighted Kappa: Nominal Scale Agreement with Provision for Scaled Disagreement or Partial Credit*, 1968.
