"""Banner exibido no terminal."""

from __future__ import annotations

import os
import sys

from ..constantes import VERSAO


class Banner:
    # Palavra SILO em matriz de pontos.
    _LETRAS = {
        "S": ("11111", "10000", "10000", "11111", "00001", "00001", "11111"),
        "I": ("11111", "00100", "00100", "00100", "00100", "00100", "11111"),
        "L": ("10000", "10000", "10000", "10000", "10000", "10000", "11111"),
        "O": ("01110", "10001", "10001", "10001", "10001", "10001", "01110"),
    }

    @classmethod
    def exibir(cls) -> None:
        """Exibe a palavra SILO em pontos no terminal."""
        cor = sys.stdout.isatty() and "NO_COLOR" not in os.environ
        azul = "\033[94m" if cor else ""
        ciano = "\033[96m" if cor else ""
        negrito = "\033[1m" if cor else ""
        reset = "\033[0m" if cor else ""

        print()
        logo = [
            "   ".join(
                " ".join("●" if bit == "1" else " " for bit in cls._LETRAS[letra][linha])
                for letra in "SILO"
            )
            for linha in range(7)
        ]
        for linha in logo:
            print(f"  {azul}{linha}{reset}")
        print()  # Espaçamento entre a logo e a frase.
        frase = "- It's all about work and obsession. -"
        print(f"  {frase:^{57}}")
        print()
