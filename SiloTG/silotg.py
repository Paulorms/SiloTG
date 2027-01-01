#!/usr/bin/env python3
"""SiloTG - Backup e arquivamento de canais do Telegram."""

import sys


def main() -> None:
    # Sem argumentos: abre a interface gráfica. Com argumentos: mantém a CLI.
    if len(sys.argv) == 1:
        from silotg_core.interface.gui import iniciar_gui
        iniciar_gui()
    else:
        from silotg_core.app import SiloTGApp
        SiloTGApp().executar()


if __name__ == "__main__":
    main()
