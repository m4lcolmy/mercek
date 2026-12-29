# Mercek

![Kitap sayfasında alan seçimi ve Türkçe çevirisi](docs/mercek.gif)

Ekrandaki Arapça yazıyı kare içine al, Türkçesini gör.

- **İnternetsiz çalışır.** Okuma da çeviri de kendi bilgisayarında yapılır.
- **Ekran kartı istemez.** İşlemci yeter.
- **Kitaplar için ayarlı.** Klasik ve ders kitaplarının basılı yazısını okur.

## Kurulum

Ubuntu 24.04, GNOME ve **X11 oturumu** gerekir. Wayland'da henüz çalışmaz.

```bash
git clone https://github.com/m4lcolmy/mercek.git
cd mercek
./kur.sh
```

`sudo` istemez. Modeller için en çok 1,7 GB indirir ve önce sorar.

## Kullanım

1. **Super+Shift+A**'ya bas.
2. Yazıyı kare içine al.
3. Çeviriyi oku. **Esc** ya da başka yere tıklamak pencereyi kapatır, **Ctrl+C** çeviriyi kopyalar.

Ne kadar seçtiğine göre farklı sonuç gelir:

- **Tek kelime:** sözlük kartı. Cümleye uyan anlam üstte; oka tıklayınca kökü, ekleri, çoğulu ya da çekimi ve Türkçedeki akrabaları açılır.
- **2-5 kelime:** kalıpsa kalıbın anlamı, değilse çevirisi; altında kelimelerin tek tek anlamı.
- **Daha uzunu:** çeviri. Nahiv, fıkıh ve hadis terimleri yerleşik Türkçesiyle verilir.

Uzun çeviride ok, okunan Arapça metni gösterir; içindeki bir kelimeye tıklarsan kartı açılır.
Pencere kenarından tutulup taşınır. Daha da küçüğü için ayarlardan **Yalnız cevap** görünümünü seç.
Ayarlar ve geçmiş, uygulama menüsündeki Mercek'tedir.

## Bilmen gerekenler

- Çeviriyi küçük bir yapay zekâ modeli yapar, **yanılabilir**. Dinî hüküm için aslına bak.
- El yazısı okumaz.
- Sözlükteki sık kelimeler elle denetlendi, seyrek olanların Türkçesi otomatik çevrildi.

## Kaldırma

```bash
./kaldir.sh
```

Ayarları ve geçmişi de silmek için `./kaldir.sh --hepsi`.

## Teşekkür

- Okuma: [Waraqa](https://github.com/ieasybooks/waraqa) (Apache-2.0). Mercek'in okuma modeli bunun ek eğitilmiş hâlidir.
- Çeviri: [Hy-MT3 1.8B](https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF) (Apache-2.0)
- Sözlük: [Wiktionary](https://en.wiktionary.org) (CC BY-SA 4.0), [CAMeL Tools](https://github.com/CAMeL-Lab/camel_tools) biçimbilim verisi (GPL v2)
- Çalıştırma: [llama.cpp](https://github.com/ggml-org/llama.cpp) (MIT)

Lisans: [Apache-2.0](LICENSE). Ayrıntı: [NOTICE](NOTICE).
