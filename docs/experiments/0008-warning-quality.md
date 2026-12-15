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
