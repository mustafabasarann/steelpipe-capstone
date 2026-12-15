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
- [ ] `data/`: sözleşme, hash ile okuma, bayraklar, gruplar
- [ ] `evaluation/splits.py` ve bölünme listesi
- [ ] Toplu veri kalite raporu
- [ ] Kabul: 833 satır, 142 sipariş, 130 grup; hiçbir grup iki kata düşmez
- [ ] Protokolü dondur (karar 0001)

## Phase 3: Referans modeller ve dar sürüm (20 Aralık)
- [ ] Metrikler, gürültü tabanı
- [ ] Dummy, kalite ortalaması, Ridge, RF, XGB, LGBM
- [ ] Tarihsel 100 tekrarı yeniden üret ve karşılaştır
- [ ] Tek sayfalık tahmin ekranı

## Phase 4: Model geliştirme (25 Aralık)
- [ ] İç içe Optuna ayarı, MLP
- [ ] Ceq ve kalite adı karşılaştırması
- [ ] Conformal aralık, SHAP
- [ ] İsteğe bağlı: CNN-LSTM, kümeleme
- [ ] **Kullanıcı onayı:** final modeller

## Phase 5: Anomali (27 Aralık)
- [ ] Fizik ve aralık kuralları, kalite–kimya tutarlılığı, Isolation Forest, düşük destek uyarısı
- [ ] Silme etkisi deneyi (yalnız eğitim katı)

## Phase 6: Ters arama (29 Aralık)
- [ ] Kısıtlı ızgara arama, reçete karşılaştırma

## Phase 7: Arayüz, NLP, rapor (2 Ocak; 3 Ocak özellik dondurma)
- [ ] Veri kontrolü, tahmin, ters arama, model güveni ekranları
- [ ] Şablon yorum ve Ollama katmanı
- [ ] Türkçe A4 PDF

## Phase 8: Kabul ve teslim (kod 5 Ocak, rapor 10 Ocak)
- [ ] Temiz kurulum denemesi, kılavuz, bağımsız denetim, demo yedeği
- [ ] Rapor için doğrulanmış tablo ve şekiller (metni öğrenciler yazar)

## Final kabul listesi
- [ ] Tek komutla kurulum ve başlatma, temiz ortamda denendi
- [ ] Testler ve ruff geçiyor, kritik denetim bulgusu yok
- [ ] RF, XGB, LGBM, MLP aynı gruplu bölünmelerde karşılaştırıldı
- [ ] R² ≥ 0.85 ve RMSE ≤ 30 sonucu tutsa da tutmasa da raporlandı
- [ ] Kalite bazında hata ve n, aralık kapsaması verildi
- [ ] Tanımlı fiziksel tutarsızlıkların tamamı yakalanıyor
- [ ] Ters arama destek dışına çıkmıyor
- [ ] Yanıt ≤ 5 sn; internet ve Ollama olmadan çalışıyor
- [ ] Rapordaki her sayı bir deney kaydına bağlı
- [ ] Git geçmişinde firma verisi yok
