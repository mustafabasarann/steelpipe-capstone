# Kullanım kılavuzu

## 1. İlk kurulum
1. Python 3.13 kurulu olmalı.
2. Proje klasöründe `powershell -ExecutionPolicy Bypass -File scripts\setup.ps1` çalıştırın.
3. Model dosyasını sağlayın. İki yol var:
   - **Hazır modeli kopyalamak:** çalışan bilgisayardaki `artifacts\models\current` klasörünü aynı yere kopyalayın.
     Kütüphane sürümleri aynı olmalı; kurulum betiği bunu sağlar.
   - **Baştan üretmek:** `configs\data.local.toml` içine Excel yolunu yazın, sonra sırayla
     `python -m steelpipe experiment configs/experiment/final_grouped.toml` (yaklaşık 1 dakika) ve `python -m steelpipe train`.
4. `powershell -ExecutionPolicy Bypass -File scripts\start.ps1` ile açın. Yapay veriyle deneme: `-Demo`.

`artifacts\models\current` firma kayıtlarından türetilmiştir. E-posta veya bulutla paylaşmayın.

## 2. Tahmin
Kaliteyi seçin, değerleri girin, **Tahmin et** düğmesine basın.
- **Beklenen aralık:** yeni sipariş testinde tahminlerin %90'ı bu aralıkta kaldı. Garanti değildir.
- **Uyarı varsa** aralık geçerli olmayabilir. Önce uyarıyı inceleyin.
- **Tahmini ne etkiledi?** Modelin geçmişten öğrendiği ilişkidir. "C'yi artırırsam şu kadar artar" anlamına gelmez.
- **Karşılaştırma için sakla:** sonraki tahminle farkı gösterir. Fark hata payından küçükse güvenilir sayılmaz.

**Hiç kaydedilmemiş kimya:** aralık bu durumda %90 değil, yaklaşık %75–85 tutar.

**Modelde olmayanlar:** çap, et kalınlığı ve çift çekim. Bu borularda hata gösterilenden büyük olabilir.

## 3. Hedefe göre ayar ara
En az bir sınır girin. Uygulama yalnız o kalitede geçmişte **birlikte kaydedilmiş** ayarları sıralar.
- **Hata payıyla birlikte hedefte:** %90 aralığın tamamı hedefin içinde. En güvenli grup.
- **Yalnız tahmin hedefte:** aralık dışarı taşıyor, hedefi kaçırma riski var.
- **Hedef dışı:** tahmin hedefi tutmuyor.
- **Benzer kayıt yok:** bu kimyaya yakın kayıt yok, tahmin dayanaksız. Hep en sonda durur.

Aynı durumdakilerde çok siparişte kullanılmış ayar üstte gelir; ilk satır en iyi ayar demek değildir. Uzama, doğrusallık
ve ölçü toleransı hesaba katılmaz. Sç.Def ve makine ürün ölçüsüne bağlı olabilir.

Bunlar onaylı üretim sınırı değildir. Seçimden önce üretim ve kalite birimi onayı gerekir.

## 4. Dosya kontrolü
**Boş şablonu indir** ile gelen sütun adlarını ve sırasını kullanın. Satırın Excel numarası, önemi ve nedeni listelenir.
- **Hata:** eksik, okunamayan veya fiziksel olarak imkânsız değer (örneğin Akma ≥ Çekme).
- **Uyarı:** geçmiş kayıtlarda görülmemiş girdi, makine, dayanım veya Akma/Çekme oranı; tahminden hata payının iki
  katından uzak ölçüm. Yanlış demek değildir: yeni siparişlerdeki doğru kayıtların yaklaşık %16'sı da uyarı alır.
- **Bilgi:** tekrar test, sıfır element, tahmin aralığının biraz dışında ölçüm.

### Yeni veri seti
Sütun adları farklı olan bir CSV veya Excel tablosunu firma kayıtlarıyla karşılaştırır.
1. Dosyayı yükleyin. Bilinen başlıklar kuralla eşleşir.
2. Kalanlar için **yerel modelden öneri iste** düğmesini kullanın veya alanı elle seçin. Modele yalnız başlıklar ve değer
   aralıkları gider. Öneriler yanlış olabilir.
3. Alanları ve birimleri kontrol edip onay kutusunu işaretleyin. Birimi seçilmeyen sütun hesaba katılmaz.
4. Sonuç bir **ön elemedir**: ürün biçimi, son ısıl işlem ve deney yöntemi tablodan anlaşılmaz. Dosya modele eklenmez.

Birim hatası veya yer değiştirmiş Çekme/Akma gibi büyük hatalar yakalanır. Küçük yazım hataları çoğunlukla fark edilmez
(deney 0008).

## 5. Dil modeliyle yorum (isteğe bağlı)
Ollama ve `qwen2.5:7b` (veya `3b`) kuruluysa metin akıcı biçimde yeniden yazılır. Yanıt denetimden geçmezse veya Ollama
kapalıysa hesaplanmış metin kalır.

Ollama varsayılan ayarda açılışta kendi sunucusuna bağlanır. Tam çevrimdışı çalışma için bir kez şunu çalıştırıp Ollama'yı yeniden
başlatın; modeller aynı çalışır:

```powershell
[Environment]::SetEnvironmentVariable("OLLAMA_NO_CLOUD", "1", "User")
```

## Sorun giderme
| Belirti | Çözüm |
|---|---|
| "no trained model found" | Modeli kopyalayın veya üretin (1. bölüm, 3. adım) |
| "other library versions" | `scripts\setup.ps1` çalıştırın, gerekirse `python -m steelpipe train` |
| Dosya okunamadı | Sütun adları ve sırası boş şablonla aynı, tek çalışma sayfası olmalı |
| İlk açılış yavaş | Kütüphaneler yüklenir, 10–20 saniye sürebilir |
