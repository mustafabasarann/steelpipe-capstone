# 0010: Önerilen adayların zor testlerdeki davranışı

**Amaç.** Kullanıcı final modeli onaylamadan önce, deney 0009'un önerdiği ayarları uygulamadaki geçici ayarlarla aynı iki zor
testte yan yana göstermek. **Öneriyi değiştirmez;** öneri 0009'un önceden yazılmış kuralından gelir.
**Komut.** `python scripts/candidate_check.py`

## Yöntem (sonuçlardan önce yazıldı, 2026-12-16)
- **Görülmemiş döküm:** 41 kimya grubu, 5 kat × 10 tekrar, uygulamadaki %90 paylarla kapsama (0009 ile aynı).
- **En yeni siparişler:** 562 kayıtla eğitim, 178 kayıtta tek test.
- Ayarlanmamış XGBoost da karşılaştırma için verilir. Ayarlar tüm kayıtlarla seçildiği için sayılar hafif iyimserdir.

## Beklenti
Kalite adını kullanmayan aday, görülmemiş dökümde Çekme için uygulamadaki ayardan daha iyi değildir (kanıt yok, yön bilinmiyor);
kapsama her ayarda %90'ın altında kalır.

## Sonuç
Commit `03fd0f3`.

| Ayar | Görülmemiş döküm Çekme MAE / kapsama | Akma MAE / kapsama | En yeni siparişler Çekme / Akma MAE |
|---|---|---|---|
| Uygulamadaki (0005: XGBoost, Ridge) | 24.4 / %66 | 28.2 / %84 | 13.6 / 23.0 |
| 0009 önerisi (XGBoost, kalite adı yok) | 28.1 / %61 | 32.7 / %76 | 13.6 / 18.7 |
| Ayarlanmamış XGBoost (0002) | **18.8 / %77** | 29.8 / %83 | 14.2 / 19.1 |

Beklenti tuttu: öneri görülmemiş dökümde daha iyi değil, açıkça daha kötü; kapsama her ayarda %90'ın altında.

**Olağan grup testinde eşli fark** (kayıtlı tahminlerden, aynı 50 bölünme, 20.000 grup bootstrap; sonuçlar görüldükten sonra hesaplandı):

| | Ayarlanmamış XGBoost | Seçim yordamı (0005) | MAE farkı [%95] |
|---|---|---|---|
| Çekme MAE / RMSE / R² | 14.0 / 19.4 / 0.91 | 14.3 / 19.7 / 0.91 | [−0.8, 0.2] |
| Akma MAE / RMSE / R² | 26.3 / 36.8 / 0.71 | 26.6 / 36.9 / 0.71 | [−0.9, 0.4] |

## Yorum
İç katlar siparişe göre ayrılıyor, ama farklı siparişler aynı kimyayı paylaşabiliyor. Ayarlama bu yüzden tanıdık kimyayı
ezberleyen ayarları ödüllendiriyor (INFERRED). Olağan testte kazanç yok, yeni kimyada kayıp var.

**Sınır.** En büyük dört kimya grubu 288, 163, 88 ve 80 kayıt. Biri dışarıda kalınca model o bölgeyi hiç görmüyor; bu test
günlük kullanımdan çok daha serttir. En yeni siparişler daha gerçekçidir ve orada fark küçüktür.

**Sonrası.** Final seçim, önceden yazılmış çok testli bir kuralla deney 0011'de yapıldı (karar 0009).
