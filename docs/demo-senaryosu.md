# Demo senaryosu (14 Ocak 2027, 13:30–17:30)

Demo **yapay veriyle** yapılır. Firma kaliteleri, ayarları ve sayıları ekrana gelmez. Aşağıdaki sayılar yapay modelindir,
proje sonucu olarak söylenmez; gerçek sonuçlar `docs/experiments/0005-nested-tuning.md` içindedir.

## Bir gün önce
1. `python scripts/demo_bundle.py` ile demo modelini yenileyin, `start.ps1 -Demo` ile açın.
2. Wi-Fi'yi kapatıp senaryoyu bir kez baştan sona geçin.
3. Proje klasörünü ve sanal ortamı ikinci bir bilgisayarda kurun (`scripts\setup.ps1`, yaklaşık 7 dakika, internet ister).
4. Senaryoyu ekran kaydına alın; son yedek budur.

## Akış (yaklaşık 4 dakika)
| Adım | Yapılacak | Görülecek | Anlatılacak |
|---|---|---|---|
| 1 | Tahmin: ORNEK-B, hazır değerlerle **Tahmin et** | Çekme 654 MPa (±12), Akma 593 MPa (±31) | Tek sayı değil, aralık veriyoruz |
| 2 | **Karşılaştırma için sakla**, C'yi 0,25 yap, yeniden tahmin et | Çekme 721 MPa ve aralık uyarısı | Model sayı verir, ama geçmişte görülmediğini söyler |
| 3 | PDF indir | Tek sayfa A4 rapor | Uyarı ve "firma onaylı değildir" metni rapora da geçer |
| 4 | Ayar ara: ORNEK-B, Çekme en az 640 | 29 ayardan 15'i hata payıyla hedefte | Yalnız geçmişte birlikte kaydedilmiş ayarlar |
| 5 | Çekme en az 700 | Hiçbiri hedefte değil, en yakınlar üstte | Çözüm yoksa uydurmuyor |
| 6 | Dosya kontrolü: boş şablon, bir satır; Çekme 71, Akma 61 | Dayanım uyarısı | kg/mm² girilmiş olabilir; satır silinmez |
| 7 | Model güveni | Hata, kapsama, kalite tablosu | Akma'nın hedefi tutmadığını kendimiz söylüyoruz |

## Sorun olursa
| Sorun | Yapılacak |
|---|---|
| Model bulunamadı veya sürüm hatası | `python scripts/demo_bundle.py` |
| Port dolu | Açık eski uygulama penceresini kapatın, yeniden başlatın |
| Ollama yavaş veya kapalı | Beklemeyin; hesaplanmış yorum zaten ekranda |
| Uygulama açılmıyor | İkinci bilgisayar, o da olmazsa ekran kaydı |
