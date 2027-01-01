#!/usr/bin/env bash
# Prepara o ambiente (.venv + dependências) e abre a interface gráfica do SiloTG.
# Funciona no Linux, no macOS e no Windows (Git Bash).
set -euo pipefail

cd -- "$(dirname -- "${BASH_SOURCE[0]}")"

erro() { printf 'ERRO: %s\n' "$*" >&2; exit 1; }

ajuda_tk() {
    erro "o Tkinter não está disponível neste Python. Instale-o e rode novamente:
  Debian/Ubuntu: sudo apt install python3-tk
  Fedora:        sudo dnf install python3-tkinter
  Arch:          sudo pacman -S tk
  Windows:       reinstale o Python (python.org) marcando 'tcl/tk and IDLE'"
}

VERSAO_OK='import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)'

venv_python() {
    if [ -x .venv/bin/python ]; then echo .venv/bin/python
    elif [ -x .venv/Scripts/python.exe ]; then echo .venv/Scripts/python.exe
    fi
}

VPY="$(venv_python)"
if [ -z "$VPY" ] || ! "$VPY" -c "$VERSAO_OK" >/dev/null 2>&1; then
    BASE=()
    ACHOU_PYTHON=0
    for candidato in python3 python "py -3" /usr/bin/python3; do
        read -r -a comando <<< "$candidato"
        # Executar de fato: no Windows, "python3" pode ser só um atalho da Microsoft Store.
        "${comando[@]}" -c "$VERSAO_OK" >/dev/null 2>&1 || continue
        ACHOU_PYTHON=1
        if "${comando[@]}" -c 'import tkinter' >/dev/null 2>&1; then BASE=("${comando[@]}"); break; fi
    done
    [ "$ACHOU_PYTHON" -eq 1 ] || erro "é necessário Python 3.10 ou superior."
    [ "${#BASE[@]}" -gt 0 ] || ajuda_tk

    echo "Criando o ambiente virtual .venv..."
    # --clear só afeta a própria .venv (ex.: copiada de outro computador).
    "${BASE[@]}" -m venv --clear .venv \
        || erro "não foi possível criar a .venv (Debian/Ubuntu: sudo apt install python3-venv)."
    VPY="$(venv_python)"
    [ -n "$VPY" ] || erro "a .venv foi criada sem um executável do Python."
fi

"$VPY" -c 'import tkinter' >/dev/null 2>&1 || ajuda_tk

MARCA=.venv/.silotg-requirements
ASSINATURA="$("$VPY" -c 'import hashlib; print(hashlib.sha256(open("requirements.txt","rb").read()).hexdigest())')"
dependencias_ok() { "$VPY" -c 'import telethon, sys; sys.exit(0 if telethon.__version__.startswith("1.") else 1)' >/dev/null 2>&1; }

if [ ! -f "$MARCA" ] || [ "$(cat "$MARCA")" != "$ASSINATURA" ] || ! dependencias_ok; then
    "$VPY" -m pip --version >/dev/null 2>&1 || "$VPY" -m ensurepip --upgrade \
        || erro "o pip não está disponível na .venv."
    echo "Instalando/atualizando dependências..."
    if "$VPY" -m pip install --upgrade -r requirements.txt; then
        printf '%s\n' "$ASSINATURA" > "$MARCA"
    else
        # cryptg é só aceleração: sem ele o programa funciona, porém mais lento.
        echo "Falha na instalação completa; tentando apenas o Telethon..."
        "$VPY" -m pip install --upgrade "Telethon>=1.36,<2.0" \
            || dependencias_ok || erro "não foi possível instalar as dependências (verifique a internet)."
        echo "AVISO: downloads podem ficar lentos sem o cryptg."
    fi
fi

dependencias_ok || erro "Telethon indisponível na .venv."

exec "$VPY" silotg.py
