"""Execução de uma corrotina em outra thread, com cancelamento seguro."""

from __future__ import annotations

import asyncio
import threading
from typing import Awaitable, Callable


class Execucao:
    """Uma execução cancelável. Use uma instância por backup."""

    def __init__(self) -> None:
        self._trava = threading.Lock()
        self._loop: asyncio.AbstractEventLoop | None = None
        self._tarefa: asyncio.Task | None = None
        self.cancelada = False

    def executar(self, fabrica: Callable[[], Awaitable[None]]) -> bool:
        """Bloqueia até o fim. Retorna False se o usuário cancelou."""
        async def principal() -> None:
            with self._trava:
                if self.cancelada:
                    return
                self._loop = asyncio.get_running_loop()
                self._tarefa = asyncio.current_task()
            try:
                await fabrica()
            finally:
                with self._trava:
                    self._tarefa = None

        try:
            asyncio.run(principal())
        except asyncio.CancelledError:
            if not self.cancelada:
                raise
        return not self.cancelada

    def cancelar(self) -> None:
        """Pode ser chamado de qualquer thread. Só o primeiro pedido tem efeito,
        para que um segundo clique não interrompa a limpeza."""
        with self._trava:
            if self.cancelada:
                return
            self.cancelada = True
            if self._tarefa is not None:
                self._loop.call_soon_threadsafe(self._tarefa.cancel)
