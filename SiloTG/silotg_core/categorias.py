"""Categorias: mapa hashtag -> categoria, nomes de pasta e classificação."""

from __future__ import annotations

import re
import unicodedata

from .constantes import PASTA_INDICES, SEM_CATEGORIA
from .texto import Texto


class MapaCategorias:
    """Constrói {"#hashtag": "Nome da categoria"} a partir das mensagens-índice."""

    @staticmethod
    def construir(textos_indices: list[str]) -> dict[str, str]:
        mapa: dict[str, str] = {}

        for texto in textos_indices:
            categoria_atual = None
            recebeu_tags = False

            for linha in texto.splitlines():
                linha = linha.strip()
                if not linha:
                    continue

                # Formato "= Categoria ="
                if linha.startswith("="):
                    categoria_atual = Texto.limpar_nome(linha.strip("= ").strip())
                    recebeu_tags = False
                    continue

                tags = Texto.extrair_hashtags(linha)
                if tags:
                    if categoria_atual:
                        for tag in tags:
                            mapa.setdefault(tag, categoria_atual)
                        recebeu_tags = True
                    continue

                # Linha de texto = título de uma nova categoria, no formato:
                #   1. Introdução
                #   #Block001
                # (ignora linhas soltas entre um "= Cabeçalho =" e suas hashtags)
                if categoria_atual is None or recebeu_tags:
                    categoria_atual = Texto.limpar_nome(linha)
                    recebeu_tags = False

        return mapa


class NomePasta:
    @staticmethod
    def gerar(categoria: str, numerar: bool = True) -> str:
        """
        "1. Introdução" -> "01_introducao" (sem acentos, minúsculas, ordenável).
        Com numerar=False -> "introducao".
        """
        if categoria in (SEM_CATEGORIA, PASTA_INDICES):
            return categoria

        prefixo = ""
        m = re.match(r"^\s*(\d+)\s*[.)\-:]\s*(.+)$", categoria)
        if m:
            if numerar:
                prefixo = f"{int(m.group(1)):02d}_"
            categoria = m.group(2)

        texto = unicodedata.normalize("NFKD", categoria)
        texto = texto.encode("ascii", "ignore").decode()
        slug = re.sub(r"[^a-z0-9]+", "_", texto.lower()).strip("_")[:60].strip("_")

        return prefixo + (slug or "sem_nome")


class Classificador:
    """Decide a categoria de cada mensagem e se ela passa pelo filtro."""

    def __init__(self, mapa: dict[str, str], albuns: dict[int, str],
                 filtro: set[str]):
        self.mapa = mapa
        self.albuns = albuns      # grouped_id -> hashtag do álbum
        self.filtro = filtro

    def tag_da_mensagem(self, msg) -> str | None:
        tags = Texto.extrair_hashtags(msg.message)
        if len(tags) == 1:
            return tags[0]
        # Álbuns: só uma mensagem leva a legenda; as outras herdam a hashtag.
        if not tags and msg.grouped_id:
            return self.albuns.get(msg.grouped_id)
        return None

    def categoria(self, msg) -> str:
        if len(Texto.extrair_hashtags(msg.message)) > 1:
            return PASTA_INDICES

        tag = self.tag_da_mensagem(msg)
        if tag is None:
            return SEM_CATEGORIA

        # Sem índice para a hashtag? Usa a própria hashtag como pasta.
        return self.mapa.get(tag) or Texto.limpar_nome(tag.lstrip("#"))

    def aceita(self, msg) -> bool:
        if not self.filtro:
            return True
        tag = self.tag_da_mensagem(msg)
        return tag is not None and tag.lstrip("#") in self.filtro
