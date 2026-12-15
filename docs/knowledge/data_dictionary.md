# Veri sözlüğü: güncel firma dosyası

Tek sayfa, ilk satır başlık üstü not, başlık ikinci satırda. 833 kayıt, 19 sütun. Aralıklar gözlenen değerlerdir,
**onaylı üretim sınırı değildir**. (VERIFIED, 2026-12-15)

| Sütun | Rol | Gözlenen aralık | Not |
|---|---|---|---|
| Sipariş | Grup anahtarı | 142 farklı | T7'ye göre lot. Özellik değil |
| Stok no | Kimlik | 831 farklı | Özellik değil |
| Sac kalite | Kategorik girdi | 25 kalite | Dengesiz |
| C | Sayısal girdi | 0.05–0.272 | Birim başlıkta yok, kütlece % (INFERRED) |
| Mn | Sayısal girdi | 0.36–1.488 | |
| Si | Sayısal girdi | 0.008–0.442 | |
| Cr, Mo, V, Ni, Cu | Sayısal girdi | 0–0.33, 0–0.03, 0–0.079, 0–0.07, 0–0.187 | Sıfırların "ölçülmedi" mi "yok" mu olduğu UNKNOWN |
| Sç.Def | Sayısal girdi | 1–1.69 | Tanımı UNKNOWN |
| Tav Fırını | Kategorik girdi | 3 | |
| Fırın Sıc. | Sayısal girdi | 844–952 | °C (INFERRED) |
| Fırın Hız | Sayısal girdi | 13–100 | Birim UNKNOWN; firma sunumu 9–19 m/dk diyor |
| Soğuk Çek. Mak. | Kategorik girdi | 6 | |
| Doğrultma Mak. | Kullanılmıyor | 508 boş | |
| Çekme (Mpa) | Hedef | 459–811, medyan 620 | |
| Akma (Mpa) | Hedef | 372–772, medyan 574 | Tüm satırlarda Çekme'den küçük |

Geometri (çap, et kalınlığı) ve çift çekim bayrağı yok.

## Tekrarlar ve gürültü tabanı (VERIFIED hesap, INFERRED yorum)
Aynı girdiye sahip 95 grup, 221 satır. Grup içi birleşik standart sapma (126 serbestlik derecesi):

| Hedef | SS (MPa) | %95 aralık | Yaklaşık R² tavanı |
|---|---|---|---|
| Çekme | 8.7 | – | 0.98 |
| Akma | 24.8 | 18.7–31.3 | 0.87 (0.79–0.92) |

Gizli değişkenler bu sapmayı büyütmüş olabilir; tavan mevcut girdiler içindir, fiziksel sınır değildir.

## Ceq
Eski dosyadaki firma sütunu tüm satırlarda `C + (Mn+Si)/6 + (Cr+Mo+V)/5 + (Ni+Cu)/15` ile uyuşuyor. O dosyada V ve Cu
sütunları eş olduğundan bu ikisinin ayrı katsayıları veriden ayırt edilemez. Güncel dosyada Ceq sütunu yok. Bkz. karar 0003.
