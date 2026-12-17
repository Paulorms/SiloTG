"""Relatório final do backup."""

from __future__ import annotations

import logging
from collections import Counter
from datetime import datetime
from pathlib import Path

from .armazenamento import ArmazenamentoJson
from .constantes import VERSAO

logger = logging.getLogger("silotg")


class RelatorioBackup:
    def __init__(self, canal: str, saida: Path, hashtags: set[str],
                 inicio: datetime, contagem: Counter, categorias: Counter):
        self.canal = canal
        self.saida = saida
        self.hashtags = hashtags
        self.inicio = inicio
        self.contagem = contagem
        self.categorias = categorias
        self.duracao = 0.0

    def finalizar(self) -> None:
        """Calcula a duração, grava o JSON e imprime o resumo."""
        self.duracao = (datetime.now() - self.inicio).total_seconds()
        dados = {
            "versao": VERSAO,
            "canal": self.canal,
            "inicio": self.inicio.isoformat(timespec="seconds"),
            "duracao_segundos": round(self.duracao),
            "filtro_hashtags": sorted(self.hashtags),
            "resultado": dict(self.contagem),
            "novas_por_categoria": dict(self.categorias),
        }
        ArmazenamentoJson.salvar(
            self.saida / "logs" / f"relatorio_{self.inicio:%Y%m%d_%H%M%S}.json",
            dados,
        )
        logger.info("Fim: %s", dados)
        self.imprimir()

    def imprimir(self) -> None:
        c = self.contagem
        print("\n========== RESULTADO ==========")
        print(f"Novas: {c['concluida']}")
        print(f"Já existiam: {c['ignorada']}")
        print(f"Filtradas: {c['filtradas']}")
        print(f"Erros: {c['erros']}")
        print(f"Categorias com itens novos: {len(self.categorias)}")
        print(f"Tempo: {round(self.duracao)}s")
        print(f"Destino: {self.saida.resolve()}")
        if c["erros"]:
            print("\nHouve erros: rode o comando de novo para tentar só o que faltou.")
