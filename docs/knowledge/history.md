# Proje geçmişi

## Tamamlanan ve çıktısı doğrulanan işler (VERIFIED)
- 100 tekrarlı rastgele 80/20 karşılaştırma: RF, XGBoost, LightGBM. Bkz. `docs/experiments/historical_100_runs.md`.
- Kalite bazlı analiz: 25 kalite, ilk 6 kalite 749 satır.
- Dış veri denetimi: Mendeley 3234 satır, 166 soğuk çekilmiş, bunların 0'ı boru ve 0'ı firmanın C/Mn/Si aralığında.
  Tüm dosyada 12 boru satırı var. Carbon/stainless dosyası ölçüm değil katalog aralığı. Sonuç: havuzlama yok.
- Codex Phase 1.2: hash ile okuma, bölünme üyelikleri, 28 test. Gerçek veriyle eğitim yapılmadı.

## Yalnızca anlatılanlar (REPORTED; sonuç olarak kullanılamaz)
Kalite adı çıkarılınca iyileşme, GroupKFold denemesi, Isolation Forest ile silmenin performansı düşürmesi,
%90 aralık, MLP ve CNN-LSTM. Dosyalarda çıktıları yok. T8'de "anomalilerden sonra düzeliyor" ifadesi silme
sonucuyla çelişiyor (CONFLICTING). Hepsi yeniden ölçülecek.

## Toplantılar
| No | Öne çıkan |
|---|---|
| T1, T3 (aynı toplantı) | Önce anomali; Sipariş/Stok özellik değil; yerel LLM; ileri ve ters hesap; tekrar testler ve toleransa dayalı ölçüt; firma verisi dış servislere verilmesin |
| T2 | En az 3 ölçülebilir başarı ölçütü; veri açılmadıkça kodlama aracı kullanılabilir |
| T4 | Temiz veri (833 satır); anomali, regresyon, yorum sırası; SHAP; CNN-LSTM denemesi |
| T5 | 50–100 tekrar ve hata grafiği; kalite bazlı sonuç; ters ızgara arama; küçük LLM yeter, RAG gereksiz; ara rapor (tarih belirsiz) |
| T6 | Üç parçalı sistem; geometri verisi hâlâ yok |
| T7 | Firma: değerler tekil ölçüm; ardışık aynı girdiler tekrar test; sol sütun lot; A4 örnek rapor isteği |
| T8 | Akma R² 0.78 kabul edilebilir bulundu; çift çekilen ürünler veride işaretli değil ve sonucu etkiliyor |
| T9 | Daha karmaşık mimari denemesi; SHAP'i tekrarlar üzerinden ortala; kümeleme ve karar ağacıyla yorum; daha çok veri istenecek |

## Faz geçmişi
- 2026-12-15: Phase 0 incelemesi bitti, plan onaylandı. Phase 1 tamamlandı.
