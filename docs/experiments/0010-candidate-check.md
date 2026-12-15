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
