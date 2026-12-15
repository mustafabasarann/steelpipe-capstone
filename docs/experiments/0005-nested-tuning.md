# 0005: İç içe ayarlama ve model seçimi

**Amaç.** Altı model ailesini ayarlamak ve "ayarla, en iyisini seç" yordamının tamamını yeni siparişlerde tarafsız ölçmek.
**Komut.** `python -m steelpipe tune configs/experiment/nested_tuning.toml`

## Yöntem (sonuçlardan önce donduruldu, 2026-12-15)
- **Dış katlar:** dondurulmuş 5 kat × 10 tekrar. Yalnız ölçüm için.
- **İç katlar:** her dış eğitim kümesinde 4 kat, aynı grup tanımı ve kalite dengesi.
- **Arama:** aile başına 40 Optuna denemesi (TPE). Ceq seçeneği ve kalite adı da aranır. İlk deneme ayarlanmamış ayardır.
- **Seçim:** en düşük iç MAE (karar 0008). Her dış katta başka model seçilebilir; `selected` satırı bu yordamın hatasıdır.
- **Final aday:** aynı yordam tüm kayıtlarda bir kez çalıştırılır. Dış kat sonuçları adayı değiştirmek için kullanılmaz.
- Aileler: kalite ortalaması, Ridge, Random Forest, LightGBM, XGBoost, MLP.

## Beklenti
1. Ayarlama Çekme MAE'sini (14.0) en çok 1 MPa, Akma MAE'sini (26.3) en çok 1.5 MPa iyileştirir.
2. Akma, R² ≥ 0.85 ve RMSE ≤ 30 hedeflerini tutmaz.
3. MLP, ağaç modellerini geçmez.
4. Akma'da seçilen aile katlar arasında değişir; modeller birbirine yakın.
