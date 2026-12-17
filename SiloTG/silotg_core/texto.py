"""Utilitários de texto."""

from __future__ import annotations

import re

from .constantes import REGEX_HASHTAG, SEM_CATEGORIA


class Texto:
    """Funções puras de manipulação de texto (sem estado)."""

    @staticmethod
    def limpar_nome(nome: str, limite: int = 100) -> str:
        nome = re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", nome)
        nome = nome.strip(" .")
        return nome[:limite] or SEM_CATEGORIA

    @staticmethod
    def extrair_hashtags(texto: str | None) -> list[str]:
        """Hashtags únicas, em minúsculas e na ordem em que aparecem."""
        vistas: dict[str, None] = {}
        for tag in REGEX_HASHTAG.findall(texto or ""):
            vistas.setdefault(tag.lower(), None)
        return list(vistas)
