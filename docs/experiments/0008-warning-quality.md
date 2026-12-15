# 0008: Uyarı kuralları ne kadar doğru çalışıyor?

**Amaç.** Üretim denetiminden sonra değişen uyarı kurallarını ölçmek: kaç doğru kayda uyarı veriyor, bilerek bozulan
kayıtların kaçını yakalıyor, uyarı alan girdilerde model hatası büyük mü? 0007'deki uyarı sayıları eski kurallara aittir.
**Komut.** `python scripts/warning_quality.py`

## Yöntem (sonuçlardan önce yazıldı, 2026-12-15)
- Profil yalnız eğitim katından kurulur, dış katın siparişlerine uygulanır (5 kat × 10 tekrar).
- Uyarı–hata ilişkisinde ölçülen Çekme ve Akma kullanılmaz; kullanılsaydı ilişki kendiliğinden çıkardı.
- Bozma: her test kaydına tek tek (a) dayanımlar kg/mm² yazılmış, (b) Çekme ve Akma yer değiştirmiş, (c) C on katı,
  (d) fırın sıcaklığı 100 °C düşük, (e) kalite adı başka bir ana kaliteyle karışmış.
- Yalnız "Hata" ve "Uyarı" sayılır, "Bilgi" sayılmaz. Az kayıtlı (<5) ve bilinmeyen kaliteler zaten hep uyarı alır; ayrıca verilir.

## Beklenti
1. Bozulmamış kayıtların %10–20'si uyarı alır.
2. (a), (b), (c), (d) ana kalitelerde %99'dan çok yakalanır. (e) %70'ten çok yakalanır.
3. Uyarı alan girdilerde model hatası daha büyüktür.

## Sonuç
**Koşu a:** commit `2963995`, 51 sn. **Koşu b:** az kayıtlı kalitelerde dayanım ve oran için tüm kayıtların aralığına bakan
düzeltmeden sonra. Koşu b'nin kuralı, koşu a'nın sonucu görülerek değiştirildi.

**Yeni siparişteki doğru kayıtların uyarı alma oranı** (iki koşuda aynı): tümü %15.5, ana kaliteler %10.9, az kayıtlı
kaliteler %57.1. En sık nedenler: kimya aralığı %5.5, proses aralığı %5.4, başka kaliteye benzeyen kimya %3.2, yeni makine %3.0.

**Bilerek bozulan kayıtların yakalanma oranı**

| Bozma | Ana kaliteler | Az kayıtlı, koşu a | Az kayıtlı, koşu b |
|---|---|---|---|
| Dayanım kg/mm² | %100 | %86.9 | %100 |
| Çekme ve Akma yer değiştirmiş | %100 | %100 | %100 |
| C on katı | %100 | %100 | %100 |
| Fırın sıcaklığı −100 °C | %99.9 | %100 | %100 |
| Yanlış ana kalite adı | %96.2 | %99.2 | %99.2 |

Az kayıtlı kalitelerde oranın bir kısmı, bu kayıtların zaten çoğunlukla uyarı almasından gelir.

**Uyarı alan girdilerde model hatası (MAE, MPa)**

| | Uyarı var | Uyarı yok |
|---|---|---|
| Çekme, tümü | 20.7 | 13.3 |
| Çekme, ana kaliteler | 19.1 | 12.8 |
| Akma, tümü | 30.5 | 25.9 |
| Akma, ana kaliteler | 27.0 | 25.7 |

## Beklentiler
1. Tuttu. 2. Tuttu. 3. Çekme'de tuttu. Akma'da ana kalitelerde fark yalnız 1.3 MPa; uyarının olmaması Akma tahminine güven
vermez. Arayüz metni bu yüzden "bu, tahminin doğru olduğunu göstermez" der.

**Sınır.** Yalnız denenen beş bozma türü ölçüldü. Küçük hatalar, örneğin C'de %10 sapma, çoğunlukla fark edilmez.
