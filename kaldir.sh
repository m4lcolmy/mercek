#!/usr/bin/env bash
# Mercek'i kaldırır. Geçmiş ve ayarlar durur; onları da silmek için: ./kaldir.sh --hepsi
set -euo pipefail
veri=${XDG_DATA_HOME:-$HOME/.local/share}
hedef=$veri/mercek
kimlik=io.github.m4lcolmy.Mercek
gdbus call --session --dest $kimlik --object-path /io/github/m4lcolmy/Mercek --method org.gtk.Actions.Activate kapat '[]' '{}' >/dev/null 2>&1 || true
[ -x "$hedef/.venv/bin/python" ] && (cd "$hedef" && PYTHONNOUSERSITE=1 .venv/bin/python -m mercek.kisayol kaldir) || true
rm -f "$veri/applications/$kimlik.desktop" "$veri/dbus-1/services/$kimlik.service" \
      "$veri/icons/hicolor/scalable/apps/$kimlik.svg" "${XDG_CONFIG_HOME:-$HOME/.config}/autostart/$kimlik.desktop"
rm -rf "${hedef:?}"
if [ "${1:-}" = --hepsi ]; then
  rm -rf "${XDG_CONFIG_HOME:-$HOME/.config}/mercek" "${XDG_STATE_HOME:-$HOME/.local/state}/mercek"
  echo "Mercek, ayarları ve geçmişi silindi."
else
  echo "Mercek kaldırıldı. Ayarlar ve geçmiş duruyor (silmek için: --hepsi)."
fi
