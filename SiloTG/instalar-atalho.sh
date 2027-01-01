#!/usr/bin/env bash
# Cria o atalho do SiloTG no menu de aplicativos e na Área de Trabalho (Linux).
set -euo pipefail

DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"

erro() { printf 'ERRO: %s\n' "$*" >&2; exit 1; }

# Usado pelo próprio atalho: mantém o terminal aberto se algo falhar.
if [ "${1:-}" = "--abrir" ]; then
    if ! bash "$DIR/iniciar.sh"; then
        read -r -p "O SiloTG foi encerrado com erro. Pressione Enter para fechar." _ || true
        exit 1
    fi
    exit 0
fi

[ "$(uname -s)" = "Linux" ] || erro "este script é para Linux. No Windows, use instalar-atalho.bat."
[ -f "$DIR/iniciar.sh" ] && [ -f "$DIR/icones/silotg.png" ] \
    || erro "extraia o ZIP inteiro antes de instalar o atalho."

# Regras de escape do formato .desktop (espaços, aspas, $, %, barras).
escapar_exec() {
    local s=$1
    s=${s//\\/\\\\\\\\}
    s=${s//\"/\\\\\"}
    s=${s//\`/\\\\\`}
    s=${s//\$/\\\\\$}
    s=${s//%/%%}
    printf '%s' "$s"
}
ICONE="$DIR/icones/silotg.png"
ICONE=${ICONE//\\/\\\\}

APPS="${XDG_DATA_HOME:-$HOME/.local/share}/applications"
mkdir -p "$APPS"
cat > "$APPS/silotg.desktop" <<FIM
[Desktop Entry]
Type=Application
Name=SiloTG
Comment=Backup de canais do Telegram
Exec=bash "$(escapar_exec "$DIR/instalar-atalho.sh")" --abrir
Icon=$ICONE
Terminal=true
Categories=Network;
StartupWMClass=Silotg
FIM
chmod +x "$APPS/silotg.desktop"
echo "Atalho criado no menu de aplicativos."

AREA="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
if [ -n "$AREA" ] && [ "$AREA" != "$HOME" ] && [ -d "$AREA" ]; then
    cp "$APPS/silotg.desktop" "$AREA/silotg.desktop"
    chmod +x "$AREA/silotg.desktop"
    # O GNOME só abre atalhos marcados como confiáveis.
    gio set "$AREA/silotg.desktop" metadata::trusted true >/dev/null 2>&1 || true
    echo "Atalho criado na Área de Trabalho."
fi
echo "Se mover a pasta do SiloTG, rode este script novamente."
