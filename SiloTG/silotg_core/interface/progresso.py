"""Contrato de progresso/log usado pela lógica, independente do terminal."""

from __future__ import annotations

from abc import ABC, abstractmethod


class Progresso(ABC):
    """Abstração que a lógica usa para reportar andamento e mensagens."""

    @abstractmethod
    def iniciar(self, chave: int, total: int | None, recebido: int = 0) -> None: ...

    @abstractmethod
    def atualizar(self, chave: int, recebido: int, total: int | None = None) -> None: ...

    @abstractmethod
    def encerrar(self, chave: int) -> None: ...

    @abstractmethod
    def log(self, texto: str) -> None: ...

    @abstractmethod
    def limpar(self) -> None: ...


class ProgressoSilencioso(Progresso):
    """Não imprime nada; guarda as mensagens de log (útil em testes)."""

    def __init__(self) -> None:
        self.mensagens: list[str] = []

    def iniciar(self, chave, total, recebido=0) -> None: pass
    def atualizar(self, chave, recebido, total=None) -> None: pass
    def encerrar(self, chave) -> None: pass
    def limpar(self) -> None: pass

    def log(self, texto: str) -> None:
        self.mensagens.append(texto)
