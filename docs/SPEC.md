# Mercek — istek (kullanıcının metni, 2026-12-29)

"Mercek" adında bir masaüstü uygulaması yap: basılı Arapça (çoğunlukla
klasik/ders) kitaplarından ekranda kare seçip Türkçeye çevirecek.

**SİSTEM:** Ubuntu 24.04, GNOME, işlemci + 32 GB RAM, RTX 3050 Ti (4 GB).
Kurulumdan sonra tamamen internetsiz.

**ÖNCELİK:** Hız. Hedef, ekran kartı kullanmadan işlemcide çalışması.

## Yapı
- OCR: Waraqa (github.com/ieasybooks/waraqa). Çok satırlı seçimde satır bulmayı da hallet.
- Çeviri: Hy-MT2 1.8B GGUF (Q4), doğrudan Arapçadan Türkçeye.
- Satırları cümleye birleştir, çeviriyi cümle cümle göster.
- Modeller arka planda yüklü beklesin, her kısayolda yeniden yüklenmesin.

## Önce dene
Arayüzü yazmadan önce vereceğim kitap görüntüleriyle test et:
1. OCR (Waraqa) çıktısını göster, hataları ben kontrol edeyim.
2. Onayladığım Arapça metni Hy-MT2 1.8B, NLLB-200 600M ve NLLB-200 1.3B ile çevir.
   Her birinin süresini, RAM kullanımını ve çevirisini yan yana göster.

Modeli ben seçeceğim, onayımı almadan devam etme.
Model sonradan ayarlardan değiştirilebilsin.

## Kullanım
- Super+Shift+A: alan seç, sonuç penceresi açılsın (en az tıklama).
- Menüden açılınca: ayarlar (kısayol, yazı boyutu, modellerin bellekte kalma süresi).
- Pencere: Türkçe çeviri, altında açılabilir Arapça metin, kopyala düğmesi, Esc ile kapanma.

## Şimdilik yok
İşaretli metin çevirisi, Anki.

## Teslim
sudo veya büyük indirme öncesi sor. Kurulum/kaldırma betiği, .desktop dosyası ve
kısayolu ekle. Her özelliği çalıştırarak dene, elle denemem gerekenleri söyle.

## Sonradan eklenenler (2026-12-29)
- **Geçmiş:** yapılan çeviriler kaydedilsin.
- **Hy-MT3 1.8B (Q4)** karşılaştırmaya ve ayarlardaki model seçeneklerine eklensin.
- **GitHub'da açık kaynak yayın.** README'nin en başında alan seçimini ve çeviriyi gösteren
  uygulama içi görüntü olsun; metin okunaklı ve kısa cümleli olsun.

## Kelime ve ibare (2026-12-29, plan onaylandı)
- Kelime, ibare ve uzun cümle **ayrı yollarla** çevrilsin. Kelimede muhtemel anlamlar ve kök.
- En iyi sözlük hangisiyse o kullanılsın; uygulama ticari yayımlanmayacak.
- Kartta **yalnız kelimeye bakan birinin gerçekten aradığı** şeyler olsun, boş şey gösterilmesin.
- Girecekler: terim bekçisi (sözlük uzun cümleyi de düzeltir), kökün Türkçedeki akrabaları,
  Arapça metinde kelimeye tıklayınca kart, klasik/bugünkü anlam ayrımı.
- **İstenmedi, ekleme:** okuma şüphesini gösterme, "bu kelimeyi kaçıncı kez soruyorsun".

## Pencere davranışı ve küçük tasarım (2026-12-29)
- Seçim ekranı GNOME'un ekran görüntüsü aracı gibi doğrudan açılsın; Süper'e basınca arkada kaybolmasın, kısayol her basışta çalışsın.
- Çeviri penceresi başka yere tıklayınca kapansın.
- Çeviri penceresi çok daha küçük olsun, "Mercek" başlığı olmasın. Seçilen: **küçük kart** (anlam ve Arapçası, gerisi oka tıklayınca) varsayılan;
  **yalnız cevap** ayarlardan seçilebilir.
- İbarede (2-5 kelime) kart **açık** gelsin: kelimelerin anlamı tıklamadan görünsün.
