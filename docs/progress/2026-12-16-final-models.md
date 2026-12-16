# Final modeller ve rapor verileri

**Yapılan.** Model denetiminin bulguları kapatıldı (deney 0009, 0010; altı yeni test boşluğu). Kullanıcının devrettiği final
seçim önceden yazılmış kuralla yapıldı (deney 0011), modeller ölçüldü (0012–0013) ve uygulamaya alındı. Rapor tabloları ve üç
şekil kayıtlardan üretiliyor (`scripts/report_assets.py`). Demo modeli final model türleriyle yenilendi.

**Değişen kararlar.** Akma: ayarlanmış Ridge → (öneri) XGBoost → Ridge + XGBoost ortalaması. Gerekçe karar 0009'da.

**Doğrulama.** 207 test ve ruff geçiyor. Uygulamanın dört ekranı firma modeliyle hatasız açılıyor; model güveni ekranı ve PDF
demo modeliyle gözle kontrol edildi. Tahmin 0.15 sn, açıklama 0.12 sn.

**Yapılmadı.** İnternet kapalıyken deneme, ikinci bilgisayarda kurulum, firma verisiyle bağımsız son test.
