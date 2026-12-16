# SteelPipe Capstone

GTÜ CSE 495/496 bitirme projesi (Muhammet Gökhan Özbek, Mustafa Başaran). Soğuk çekilmiş çelik boruların
Çekme (UTS) ve Akma (YS) dayanımını MPa cinsinden tahmin eden, yerelde çalışan karar destek uygulaması.

## Oturuma başlarken
1. `docs/00_STATUS.md`: neredeyiz, sıradaki iş.
2. `docs/TASKS.md`: fazlar, görevler, kabul listesi.
3. İşe göre: `docs/decisions/` (bağlayıcı kararlar), `docs/knowledge/`, `docs/open_questions.md`.

Faz bitince STATUS ve TASKS'i güncelle, `docs/progress/` altına kısa rapor yaz, yerel commit at.

## Değişmez kurallar
- **Salt okunur:** `_reference_archive/`, masaüstündeki `Bitirme/` ve `SteelPipe-Capstone/`. Asla değiştirme.
- **Gizlilik:** Firma satırı, sipariş/stok numarası, toplantı metni; commit'e, log'a, prompt'a veya dış servise girmez.
  Gerçek veride yalnız toplu çıktı yazdır. Ham satır gerekiyorsa önce kullanıcıya sor. Uzak depo özel GitHub deposu `steelpipe-capstone`;
  yalnız kullanıcı isteyince, `gokhan/final-uygulama` dalına push. `main` ve force push için ayrıca sor.
- **Sonuç uydurma.** Her sayı bir deney kaydına bağlı olmalı. Etiketler: VERIFIED, REPORTED, INFERRED, CONFLICTING,
  UNKNOWN, PLANNED. Hedefi tutmayan sonuç da olduğu gibi yazılır.
- **Sızıntı yok.** Sipariş ve Stok no özellik değildir. Her öğrenilen adım yalnız eğitim katında fit edilir.
  Dış kat, ayar veya model seçiminde kullanılmaz.
- **Satır silme yok.** Şüpheli kayıt bayraklanır.
- **Reçete:** Yalnız geçmişte gözlenmiş destek içinde öneri. "Onaylı üretim sınırı" deme.
- **LLM sayı üretmez.** Yalnız hesaplanmış bilgiyi cümleye döker, şablon yedeği hep çalışır.

## Kullanıcıdan onay gerekenler
Final model seçimi, eski `data.xlsx` kullanımı, ham satır görme, veri silme, reçete sınırları, dışarıya aktarım,
dondurulmuş değerlendirme protokolünü değiştirme, PyTorch kurulumu. Gündelik teknik ayrıntı için sorma.

## İletişim
Kullanıcıyla Türkçe konuş. Kod, adlar ve docstring İngilizce; arayüz ve rapor metni Türkçe.
Önemli kararda ne, neden, nasıl test edildi açıkla. Teslim edilecek sunumu hazırlama; veri, şekil ve kontrol sağla.

## Komutlar (PowerShell)
Ortam OneDrive dışında: `C:\Users\muham\.venvs\steelpipe`

```powershell
$py = "$env:USERPROFILE\.venvs\steelpipe\Scripts\python.exe"
& $py -m pytest
& $py -m ruff check .
& $py -m ruff format --check .
& $py -m steelpipe env
& $py -m steelpipe data-check          # veri toplamları
& $py -m steelpipe data-splits         # dondurulmuş bölünmeler
& $py -m steelpipe experiment <toml>   # deneyi bir kez çalıştırır
& $py -m steelpipe compare <deney>     # model çiftleri
& $py -m steelpipe tune configs/experiment/nested_tuning.toml   # iç içe ayarlama, ~35 dk
& $py -m steelpipe train               # configs/model.toml -> artifacts/models/current
& $py -m streamlit run app/streamlit_app.py
& $py scripts/report_assets.py         # rapor tabloları ve şekilleri (docs/rapor)
& $py scripts/demo_bundle.py           # yapay veriyle demo modeli
powershell -ExecutionPolicy Bypass -File scripts\start.ps1 -Demo   # demo ekranı, firma verisi yok
```

Yeni makinede kurulum: `scripts\setup.ps1`. Ekran görüntüsü ve arama ekranı denemesi demo modeliyle yapılır.
Birebir sürümler `requirements.lock.txt` içinde.

## Yapı
`src/steelpipe/` paket, `app/` Streamlit, `configs/` ayarlar, `tests/` yalnız sentetik veri,
`artifacts/` git dışı çıktılar. Hedef modül haritası: `docs/knowledge/architecture.md`.
Subagent tanımları `.claude/agents/`. Subagent raporu kanıt sayılmaz; testi ve çıktıyı ana ajan doğrular.
