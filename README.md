# SteelPipe

Soğuk çekilmiş çelik boruların Çekme ve Akma dayanımını (MPa) tahmin eden, tamamen yerelde çalışan karar destek
uygulaması. GTÜ CSE 495/496 bitirme projesi, Muhammet Gökhan Özbek ve Mustafa Başaran.

## Ne yapar?
- **Tahmin:** dayanım, %90 aralık, uyarılar, etkileyen girdiler, Türkçe yorum, A4 PDF, iki reçeteyi karşılaştırma.
- **Hedefe göre ayar ara:** geçmişte birlikte kaydedilmiş proses ayarlarını hedefe göre sıralar.
- **Dosya kontrolü:** Excel dosyasındaki hatalı ve olağan dışı kayıtları gösterir, hiçbir şeyi silmez.
- **Model güveni:** yeni siparişlerdeki hata, aralık kapsaması, kalite bazlı sonuçlar.

## Kurulum ve başlatma (Windows, Python 3.13)
```powershell
powershell -ExecutionPolicy Bypass -File scripts\setup.ps1
```
```powershell
powershell -ExecutionPolicy Bypass -File scripts\start.ps1
```
Firma verisi olmadan, yapay veriyle denemek için `start.ps1 -Demo`.

Kullanım: [docs/kullanim-kilavuzu.md](docs/kullanim-kilavuzu.md). Durum: [docs/00_STATUS.md](docs/00_STATUS.md).
Sonuçların kaynağı: [docs/experiments/](docs/experiments/README.md).

## Gizlilik
Firma verisi, modeller ve deney çıktıları güncel sürümde yoktur. **Depo özel kalmalı:** ilk sürümün commit geçmişinde firma
Excel'i bulunur. Uygulama internete çıkmaz; dil modeli yalnız bu bilgisayardaki
Ollama'dır ve isteğe bağlıdır.
