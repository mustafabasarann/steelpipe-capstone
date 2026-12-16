# Görevler

Tarihler en geç bitiş tarihidir. `[x]` yalnız doğrulanmış iş için kullanılır.

## Phase 1: Temel (16 Aralık)
- [x] Güvenli `.gitignore`, yerel git
- [x] Sanal ortam, paketler
- [x] CLAUDE.md, bilgi tabanı, kararlar, deney şablonu
- [x] Subagent tanımları
- [x] Test altyapısı ve gizlilik testi
- [x] İlk commit

## Phase 2: Veri katmanı (18 Aralık)
- [x] `data/`: sözleşme, hash ile okuma, bayraklar, gruplar
- [x] `evaluation/splits.py` ve bölünme listesi
- [x] Toplu veri kalite raporu
- [x] Kabul: 833 satır, 142 sipariş, 130 grup; hiçbir grup iki kata düşmez
- [x] Protokolü dondur (karar 0001)

## Phase 3: Referans modeller ve dar sürüm (20 Aralık)
- [x] Metrikler, gürültü tabanı
- [x] Dummy, kalite ortalaması, Ridge, RF, XGB, LGBM
- [x] Tarihsel 100 tekrarı yeniden üret ve karşılaştır
- [x] Tek sayfalık tahmin ekranı

## Phase 4: Model geliştirme (25 Aralık)
- [x] İç içe Optuna ayarı, MLP
- [x] Ceq ve kalite adı karşılaştırması
- [x] Conformal aralık, SHAP
- [x] Duyarlılık: aynı kimyalı kayıtlar çıkarılınca hata; zamana göre ayrılmış ikincil test
- [ ] İsteğe bağlı: CNN-LSTM, kümeleme
- [x] Final modeller (karar kullanıcıdan devralındı, karar 0009)

## Phase 5: Anomali (27 Aralık)
- [x] Fizik ve aralık kuralları, kalite–kimya tutarlılığı, Isolation Forest, düşük destek uyarısı
- [x] Yeni dosyalarda yazım farkı olan kalite adları ve yer tutucu sipariş no ("-") uyarısı
- [x] Silme etkisi deneyi (yalnız eğitim katı)

## Phase 6: Ters arama (29 Aralık)
- [x] Kaydedilmiş ayarlarda arama, reçete karşılaştırma
- [x] Girdilerin birlikte gözlenip gözlenmediği kontrolü
- [x] Sıcaklığı güvenilir ayar kolu gibi sunma (deney 0002)

## Phase 7: Arayüz, NLP, rapor (2 Ocak; 3 Ocak özellik dondurma)
- [x] Veri kontrolü, tahmin, ters arama, model güveni ekranları
- [x] Şablon yorum ve Ollama katmanı
- [x] Türkçe A4 PDF

## Phase 8: Kabul ve teslim (kod 5 Ocak, rapor 10 Ocak)
- [x] Temiz kurulum denemesi, kılavuz
- [x] Bağımsız denetim: üretim ve model doğrulama; bulgular düzeltildi
- [x] Demo senaryosu
- [ ] Demo provası, ikinci bilgisayar ve ekran kaydı (öğrenciler)
- [x] Rapor için doğrulanmış tablo ve şekiller: `docs/rapor/`
- [ ] Rapor metni, sunum ve video (öğrenciler)

## Ek çalışma: dış veri ve yerel LLM (16 Aralık)
- [x] Yerel modellerin ve çevrimdışı çalışmanın denetimi (0014)
- [x] "Yeni veri seti" ekranı
- [x] Dış veri taraması ve uyumluluk sınıfları
- [x] Kontrollü deney (0015), olumsuz sonuç
- [ ] Dalın `main`'e alınması (kullanıcı kararı)
- [ ] Eski 2.405 satırlık dosya için firma onayı (kullanıcı)

## Final kabul listesi
- [x] Tek komutla kurulum ve başlatma, temiz ortamda denendi
- [x] Testler ve ruff geçiyor, kritik denetim bulgusu yok
- [x] RF, XGB, LGBM, MLP aynı gruplu bölünmelerde karşılaştırıldı
- [x] R² ≥ 0.85 ve RMSE ≤ 30 sonucu tutsa da tutmasa da raporlandı
- [x] Kalite bazında hata ve n, aralık kapsaması verildi
- [x] Tanımlı fiziksel tutarsızlıkların tamamı yakalanıyor
- [x] Ters arama destek dışına çıkmıyor
- [x] Yanıt ≤ 5 sn; Ollama olmadan çalışıyor
- [ ] İnternet bağlantısı kapalıyken denendi
- [ ] Rapordaki her sayı bir deney kaydına bağlı
- [x] Bu projenin commit'lerinde firma verisi yok (depoya birleştirilen Aralık 2026 tarihli ilk sürümde Excel var; depo özel kalmalı)
