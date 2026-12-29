#!/usr/bin/env bash
# Mercek'i bu kullanıcı için kurar. sudo istemez.
set -euo pipefail
kaynak=$(dirname "$(readlink -f "$0")")
veri=${XDG_DATA_HOME:-$HOME/.local/share}
hedef=$veri/mercek
kimlik=io.github.m4lcolmy.Mercek
surum=https://github.com/m4lcolmy/mercek/releases/download/modeller-1
sozluk=https://github.com/m4lcolmy/mercek/releases/download/modeller-2

[ "$(uname -m)" = x86_64 ] || { echo "Mercek şimdilik yalnız 64 bit Intel/AMD bilgisayarda çalışıyor."; exit 1; }
if ! /usr/bin/python3 -c 'import gi, venv, ensurepip
gi.require_version("Gtk","4.0"); gi.require_version("Adw","1"); gi.require_version("GdkX11","4.0")
from gi.repository import Adw; assert Adw.MINOR_VERSION >= 5' 2>/dev/null; then
  echo "Önce şu paketler gerekiyor (bir kez):"
  echo "  sudo apt install python3-venv python3-gi gir1.2-gtk-4.0 gir1.2-adw-1"
  exit 1
fi
[ "${XDG_SESSION_TYPE:-x11}" = x11 ] || echo "UYARI: Mercek şimdilik X11 oturumunda çalışıyor. Giriş ekranında 'Ubuntu on Xorg' seç."

# --- eksik modeller ---
declare -A adres=(
  [waraqa/mercek.onnx]=$surum/mercek.onnx
  [waraqa/lines.onnx]=https://huggingface.co/ieasybooks-org/waraqa/resolve/main/book/lines.onnx
  [dil/harf.npz]=$surum/harf.npz
  [dil/sonek.txt]=$surum/sonek.txt
  [sozluk/sozluk.db]=$sozluk/sozluk.db
  [sozluk/kok.db]=$sozluk/kok.db
  [ceviri/Hy-MT3-1.8B-Q4_K_M.gguf]=https://huggingface.co/tencent/Hy-MT3-1.8B-GGUF/resolve/main/Hy-MT3-1.8B-Q4_K_M.gguf
)
llama=https://github.com/ggml-org/llama.cpp/releases/download/b13792/llama-b13792-bin-ubuntu-x64.tar.gz
eksik=()
for d in "${!adres[@]}"; do
  [ -f "$kaynak/models/$d" ] || [ -f "$hedef/models/$d" ] || eksik+=("$d")
done
if [ ${#eksik[@]} -gt 0 ]; then
  echo "İndirilecek modeller: ${eksik[*]}"
  read -rp "Toplam en çok 1,7 GB. İndirilsin mi? [e/H] " yanit
  [[ $yanit = [eE]* ]] || exit 1
fi

# --- dosyalar ---
gdbus call --session --dest $kimlik --object-path /io/github/m4lcolmy/Mercek --method org.gtk.Actions.Activate kapat '[]' '{}' >/dev/null 2>&1 || true
mkdir -p "$hedef"/models/{waraqa,dil,ceviri,sozluk} "$hedef/vendor"
for d in mercek veri; do
  rm -rf "${hedef:?}/$d"
  cp -r "$kaynak/$d" "$hedef/$d"
done
cp "$kaynak"/{mercek.sh,kaldir.sh,gereksinimler.txt} "$hedef/"
koy() { cp -lL "$1" "$2" 2>/dev/null || cp -L "$1" "$2"; }  # aynı diskteyse yer kaplamadan bağlar
for d in "${!adres[@]}"; do
  if [ -f "$kaynak/models/$d" ]; then
    rm -f "$hedef/models/$d"; koy "$kaynak/models/$d" "$hedef/models/$d"
  elif [ ! -f "$hedef/models/$d" ]; then
    echo "İndiriliyor: $d"
    curl -fL --progress-bar -C - -o "$hedef/models/$d.yarim" "${adres[$d]}"
    mv "$hedef/models/$d.yarim" "$hedef/models/$d"
  fi
done
# Kaynak klasörde başka çeviri modelleri varsa onlar da ayarlarda çıksın
for m in Hy-MT2-1.8B-Q4_K_M.gguf nllb-1.3b nllb-600m; do
  if [ -e "$kaynak/models/ceviri/$m" ] && [ ! -e "$hedef/models/ceviri/$m" ]; then
    cp -rlL "$kaynak/models/ceviri/$m" "$hedef/models/ceviri/$m" 2>/dev/null || cp -rL "$kaynak/models/ceviri/$m" "$hedef/models/ceviri/$m"
  fi
done
if [ ! -x "$(find "$hedef/vendor" -name llama-server -print -quit)" ]; then
  eski=$(find "$kaynak/vendor" -name llama-server -print -quit 2>/dev/null || true)
  if [ -n "$eski" ]; then cp -r "$(dirname "$eski")" "$hedef/vendor/"
  else curl -fL --progress-bar "$llama" | tar -xz -C "$hedef/vendor"; fi
fi

# --- Python ortamı ---
echo "Python ortamı hazırlanıyor…"
export PYTHONNOUSERSITE=1
# Sistemden yalnız GTK bağı (gi) alınır; öbür paketler buraya özeldir
[ -x "$hedef/.venv/bin/python" ] || /usr/bin/python3 -m venv "$hedef/.venv"
mkdir -p "$hedef/.venv/sistem"
ln -sfn "$(/usr/bin/python3 -c 'import gi, os; print(os.path.dirname(gi.__file__))')" "$hedef/.venv/sistem/gi"
echo "$hedef/.venv/sistem" > "$("$hedef/.venv/bin/python" -c 'import site; print(site.getsitepackages()[0])')/mercek.pth"
"$hedef/.venv/bin/pip" install -q --disable-pip-version-check -r "$hedef/gereksinimler.txt"

# --- menü, arka plan hizmeti, kısayol ---
mkdir -p "$veri"/{applications,dbus-1/services,icons/hicolor/scalable/apps}
cp "$kaynak/veri/$kimlik.svg" "$veri/icons/hicolor/scalable/apps/"
cat > "$veri/applications/$kimlik.desktop" <<D
[Desktop Entry]
Type=Application
Name=Mercek
Comment=Ekrandaki Arapça yazıyı Türkçeye çevirir
Exec="$hedef/mercek.sh"
Icon=$kimlik
Categories=Office;Utility;
Keywords=arapça;çeviri;ocr;kitap;
DBusActivatable=true
StartupNotify=true
Actions=sec;

[Desktop Action sec]
Name=Alan seç ve çevir
Exec=gapplication action $kimlik sec
D
cat > "$veri/dbus-1/services/$kimlik.service" <<D
[D-BUS Service]
Name=$kimlik
Exec=$hedef/mercek.sh --gapplication-service
D
update-desktop-database -q "$veri/applications" 2>/dev/null || true
gtk-update-icon-cache -qtf "$veri/icons/hicolor" 2>/dev/null || true
gdbus call --session --dest org.freedesktop.DBus --object-path /org/freedesktop/DBus --method org.freedesktop.DBus.ReloadConfig >/dev/null || true
cd "$hedef"
.venv/bin/python -c 'from mercek.ana import otomatik; otomatik(True)'
.venv/bin/python -m mercek.kisayol kur || true
.venv/bin/python -c 'import mercek.ocr, mercek.ceviri, mercek.uygulama; mercek.ocr.Okuyucu()'
echo "Kuruldu. Super+Shift+A ile alan seçebilirsin. Ayarlar: uygulama menüsünde Mercek."
