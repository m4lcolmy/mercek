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
- Seçim ekranı pencere değil **örtüdür** (`ekran.ortu_yap`, override-redirect) ve klavyeyi tutar (`ekran.klavyeyi_tut`): Süper, Alt+Tab, Alt+F4 işlemez,
  Esc ekran.py'nin kendi X bağlantısından gelir. Fare 60 sn durursa vazgeçilir (klavye tutulurken ekran kilitlenemez). GTK boyu %80'e kısar → `set_size_request`.
- Kısayol her basışta çalışmalı: açık kalmış seçim kapatılıp yenisi açılır. Kendi pencerelerimiz seçimde gizlenmez, `ekran.saydam` ile görünmez olur (yeri, odağı bozulmasın).
- Çeviri penceresi başka pencereye geçilince **kapanır** (kullanıcı istedi), Süper'e basınca kapanmaz: `_NET_ACTIVE_WINDOW` izlenir (`_one_gecen`). Elle taşınınca bir daha yeri değiştirilmez.
- Popover `autohide=True` klavyeyi kilitler, kısayol ve Süper çalışmaz; kelime kartı bu yüzden `autohide=False`.
- Arayüz denemesi: Xephyr içinde ayrı D-Bus ile `gnome-shell --x11`; kullanıcının ekranını meşgul etme.
  `servicedir`siz bir D-Bus ayarıyla açılırsa portal beklemesi (25 sn) olmaz; iç ekran 1600x1200 olur.
- Kelimeye satır bağlamı vermek çeviriyi tutarlı iyileştirmedi (10 kelimede 3 iyi, 2 kötü); alınmadı.
- Yayın (2026-12-29): github.com/m4lcolmy/mercek, Apache-2.0. `kur.sh` okuma modellerini `modeller-1` sürümünden indirir;
  model değişince yeni sürüm (`modeller-2`…) aç, eskisinin üstüne yazma. README görüntüsünde kitap sayfası değil, kendi ürettiğimiz sayfa var.

## Kelime kartı ve terim bekçisi (2026-12-29'da başladı)
- Karar: anlam **sözlükten**, model yalnız Türkçeleştirir ve cümleyi çevirir. Kaynaklar: Wiktionary (kaikki dökümü), CAMeL calima-msa-r13
  (kök, ek, hareke; GPL v2 → `kok.db` ayrı dosya), Türkçe Vikisözlük, elle yazılanlar. Klasik Arapça sözlükler (islamlab) **alınmadı**: tanımları Arapça.
- Kullanıcı istemedi: okuma şüphesi göstergesi, "kaçıncı kez soruyorsun". Kartta boş satır, dilbilgisi süsü olmasın.
- Veri hattı (sırayla): `wikt_oz.py` → `kok_kur.py` → `sozluk_siklik.py` → `sozluk_ham.py` → `sozluk_cevir.py [en az sıklık]` (llama-server 8391'de,
  `vendor/vulkan`, `--device Vulkan1 -ngl 99 -np 8`; kaldığı yerden sürer) → `sozluk_kur.py` → `models/sozluk/sozluk.db`.
- Elle düzeltme yerleri: `veri/sozluk_elle.txt` (maddeler), `ibare_elle.txt` (kalıplar), `oncelik.txt` (aynı yazılışta hangisi önce), `terim.txt`
  (uzun cümlede modele verilen karşılıklar). Değişince `sozluk_kur.py` koşulur.
- `mercek/kok.py` çözümleyici (PyTorch'suz), `mercek/sozluk.py` kart (`Kart`, `Madde`, `Sozluk.kart/terimler/ibare`), `isci.py`: `_kisa` (1–5 kelime),
  `tikla` → `bildir(no,"tik",(kelime,Kart))`, `kart` → "kart", "kart_bitti". Doğru anlam: satır çevrilir, çeviride karşılığı geçen anlam öne alınır (25 örnekte 12 → 20).
- Sözlük SQLite'ı yalnız işçi iş parçacığından okunur (aynı anda okuma bozuk satır veriyor).
- Ölçüm (2026-12-29, görülmemiş örnekler): sayfalarından 65 kelimenin 62'sinde, başka klasik metinlerden 60 kelimenin 54'ünde kart çıktı.
  Doğru anlamı seçme 25 örnekte 21. Okuma üç sahnede eskisiyle birebir aynı.
- Denendi, alınmadı: ibareyi satırıyla birlikte çevirtmek (model fazlasını çeviriyor), ibarede kelime anlamlarını modele ipucu vermek (kopyalıyor).
- Seçilebilir Gtk.Label'da GestureClick "released" gelmez; `sonuc.py` bırakmayı EventControllerLegacy'den alır, olayı `get_current_event()` ile okur.
- Pencere testi: iç oturumda seçim ekranı **boyanmadan** fareye basma (tıklama arkadaki pencereyi öne alır, seçim takılır).
- Yayın: `sozluk.db` ve `kok.db` **`modeller-2`** sürümünde; `kur.sh` oradan indirir. Sözlük değişince önce yeni sürüm yüklenir, sonra kod gönderilir.
  `kur.sh` kurulu olan dosyayı yeniden indirmez: yeni sözlük için dosya adı ya da denetimi de değişmeli.
- Kart tasarımı (kullanıcı 2026-12-29'da düzelttirdi): Türkçe asla heceden bölünmez, yer boşa harcanmaz, Arapça **Noto Naskh Arabic** (Amiri değil; Claude'daki
  okuma yazı tipi de bu). Kartların hepsini bir arada görmek için `kart_yap` çıktısını tek pencereye dizip koyu ve açık temada bak.
- Özel adlar: `veri/ad_elle.txt` (elle), gerisini `scripts/ozel_ad.py` harekesinden Türkçe yazar. Ders: Wiktionary'nin "a male given name" anlamı içi boş diye
  **atılmaz**, ad olarak gösterilir (yoksa طه "İslam peygamberi" çıkıyordu). Cümle çevirisinde ad geçiyorsa (Taha, Hasan) ad anlamı öne gelir.
- Küçük pencere (kullanıcı 2026-12-29'da seçti): başlık yok, en yazıya göre (`GENIS` 40 harf), yazı 11 punto. `gorunum` ayarı: "kart" (varsayılan) ya da "cevap".
  `kart_yap(kart, boy, hal, araclar)` üç hâlde çizer: "kapali", "acik", "cevap". İpucu balonu yazıyı kapatmasın.
- Kaydırma çubuğu boşta bile 50 piksel yer ister (politika EXTERNAL). Büyük CSS gölgesi küçük pencerede çizgi yapar. GTK arka arkaya boy isteğini yutabilir (`_boy_denetle`).
- Kapanan pencere hemen saydam yapılır; yoksa GNOME'un kapanış canlandırması yeni seçimin görüntüsüne girip okunur.
- README GIF'i: kendi sayfamız, iç oturumda çekildi; arayüz değişince yeniden çekilir.
