#!/usr/bin/env python3
"""
SiloTG - Backup e arquivamento de canais do Telegram.

Baixa mensagens e mídias de um canal, organiza tudo em pastas por categoria
(a partir das hashtags e dos "índices" publicados no próprio canal) e permite
retomar backups interrompidos.

Exemplos:
    python3 silotg.py @meucanal
    python3 silotg.py https://t.me/meucanal --hashtag F1 F2
    python3 silotg.py @meucanal --sem-midia
    python3 silotg.py @meucanal --max-mb 500 -o ~/Backups

Requer autorização para acessar o canal. Uso pessoal e conteúdo autorizado.
"""

from silotg_core.app import SiloTGApp


def main() -> None:
    SiloTGApp().executar()


if __name__ == "__main__":
    main()
