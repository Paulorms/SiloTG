"""Trabalhadores assíncronos que consomem a fila de mensagens."""

from __future__ import annotations

import asyncio
import logging
from collections import Counter

from .arquivador import ArquivadorMensagens
from .categorias import Classificador
from .interface.progresso import Progresso

logger = logging.getLogger("silotg")


class Trabalhador:
    """Consome mensagens da fila; vários trabalhadores baixam em paralelo."""

    def __init__(self, fila: asyncio.Queue, arquivador: ArquivadorMensagens,
                 classificador: Classificador, painel: Progresso,
                 contagem: Counter, categorias: Counter, total: int):
        self.fila = fila
        self.arquivador = arquivador
        self.classificador = classificador
        self.painel = painel
        self.contagem = contagem
        self.categorias = categorias
        self.total = total

    async def executar(self) -> None:
        while True:
            posicao, msg = await self.fila.get()
            try:
                resultado = await self.arquivador.processar(msg)
                self.contagem[resultado] += 1
                if resultado == "concluida":
                    self.categorias[self.classificador.categoria(msg)] += 1

                if resultado != "ignorada" or posicao % 200 == 0:
                    self.painel.log(f"[{posicao}/{self.total}] ID {msg.id}: {resultado}")

            except Exception as erro:  # um erro não derruba o backup inteiro
                self.contagem["erros"] += 1
                logger.exception("Erro na mensagem %s", msg.id)
                self.painel.log(f"[ERRO] Mensagem {msg.id}: {erro}")

            finally:
                self.fila.task_done()
