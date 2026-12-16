# 0006: Anomali uyarıdır, silme değildir

**Karar.** Kurallar ve Isolation Forest yalnız bayrak üretir. Silmenin etkisi kontrollü deneyle, yalnız eğitim
katından çıkarılarak ölçülür; test satırları hiçbir zaman çıkarılmaz.

**Neden.** Alışılmadık kayıt hatalı kayıt değildir. Geçmişteki silme etkisi ifadeleri çelişiyor ve çıktıları yok.
