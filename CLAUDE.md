# Mercek

Ekrandan seçilen basılı Arapça metni internetsiz Türkçeye çeviren masaüstü uygulaması.
**İsteğin tamamı: `docs/SPEC.md`. Her işten önce oku.**

## Kurallar
- Sıra: OCR denemesi → kullanıcı Arapçayı onaylar → dört çeviri modeli karşılaştırması →
  kullanıcı modeli seçer → ancak ondan sonra arayüz. (2026-12-29: OCR onaylandı, **Hy-MT3 1.8B** seçildi.)
- sudo ya da büyük indirme öncesi sor. "Şimdilik yok" listesindekileri ekleme.
- Kitap görüntüleri ve modeller git'e girmez.

## Komutlar
```bash
.venv/bin/python scripts/ocr_dene.py deneme/goruntuler/*.png   # → deneme/sonuc/ocr.html
.venv/bin/python scripts/ocr_olc.py                         # hata sayısı ve süre
./kur.sh                                                    # ~/.local/share/mercek'e kurar (kod değişince yeniden)
./kaldir.sh [--hepsi]
gapplication action io.github.m4lcolmy.Mercek sec           # kısayolun yaptığı iş
.venv/bin/python scripts/karsilastir_model.py --sahne duz|masaustu|koyu --her 4 models/waraqa/mercek.onnx
.venv/bin/python scripts/ceviri_karsilastir.py deneme/onayli.json  # → deneme/sonuc/ceviri.html
```

## Bilinenler
- Makine: Ryzen 7 6800H (8 çekirdek, AVX2; AVX-512 yok), GNOME 46, oturum **X11**.
- Waraqa'ya `lines.onnx` (satır bulucu, 4,8 MB) verilince çok satırlı görüntüyü kendi böler.
  Sayfa düzeni ve tablo modelleri (172 MB + 8 MB) gerekmiyor.
- `.venv` şimdilik sistem paketlerini kullanıyor (onnxruntime, cv2, numpy, Pillow);
  kurulum betiği yazılırken temiz ortama geçilecek.
- NLLB-200 600M (CTranslate2 int8) bu bilgisayarda zaten var:
  `~/.cache/huggingface/hub/models--JustFrederik--nllb-200-distilled-600M-ct2-int8`.
- Kullanıcının gerçek kareleri çok küçük: tek kelime ya da kısa satır, 23–51 piksel yüksek.
- Satırlar özgün boyutta bulunur, sonra **her satır ayrı** 2 kat büyütülür (`mercek/ocr.py`).
  Hata 23 → 6. Görüntünün tamamını büyütmek sık satırları birbirine yapıştırıyor.
- OCR yolu (`mercek/ocr.py`): seçim **çevresiyle** okunur → satır 3 biçimde (ham, keskin, dar) okunup
  olasılıklar ortalanır → harf dil modeli (`coz.py`, `dil.py`; alfa .25, beta .4) → kelime sonu
  düzeltmesi (`models/dil/sonek.txt`). Bir seçim ~0,15 sn.
- Model `models/waraqa/mercek.onnx`: Waraqa v1'e sentetik satırlarla 20 dk ek eğitim, ağırlıklar
  %25 v1 + %75 yeni (`egitim_uret.py`, `egit.py`, `disa_aktar.py`; ortam `.venv-egitim`).
  Kullanıcının sayfaları eğitime **girmez**, yalnız sınavdır.
- Ölçüm: `karsilastir_model.py` (kullanıcının sayfaları), `bagimsiz.py` (yayımlanmış başka görüntüler).
  Her OCR değişikliğinde ikisi de koşulur.
- Denendi, alınmadı: sözlükle nokta düzeltmesi (ب/ت/ن, ف/ق…) — doğru kelimeleri bozuyor.
- `dil/harf.npz` 224 MB, budanmadan yayımlandı; budanırsa üç sahne yeniden ölçülür.
- `tokenizers` 1.x arayüzü değişti (`encode` yok); **`tokenizers<1`** kullan.
- Uygulama: `uygulama.py` (GTK4/libadwaita, D-Bus hizmeti), `secim.py`, `sonuc.py`, `ana.py` (ayarlar, geçmiş),
  `isci.py` (tek iş parçacığı: OCR + çeviri), `ceviri.py` (llama-server / NLLB), `kisayol.py`, `ekran.py` (yalnız X11).
- Çevre, seçimin durduğu kâğıtla sınırlanır (`ocr.sayfa`); yoksa masaüstü/pencere kenarı satır bulmayı bozuyor.
  OCR değişince **üç sahne de** ölçülür. Okuyucu emin değilse (`EMIN`) daha dar çevreyle yeniden okur.
- GTK4/X11: tam ekran pencereye `set_default_size` verilmezse tam ekran olmuyor; pencere türü UTILITY yapılırsa da.
- Arayüz denemesi: Xephyr içinde ayrı D-Bus ile `gnome-shell --x11`; kullanıcının ekranını meşgul etme.
- Kelimeye satır bağlamı vermek çeviriyi tutarlı iyileştirmedi (10 kelimede 3 iyi, 2 kötü); alınmadı.
- Yayın (2026-12-29): github.com/m4lcolmy/mercek, Apache-2.0. `kur.sh` okuma modellerini `modeller-1` sürümünden indirir;
  model değişince yeni sürüm (`modeller-2`…) aç, eskisinin üstüne yazma. README görüntüsünde kitap sayfası değil, kendi ürettiğimiz sayfa var.
