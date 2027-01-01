"""Configuração de execução."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path


@dataclass
class Config:
    api_id: int
    api_hash: str
    telefone: str | None
    canal: str
    saida: Path
    sessao: str
    hashtags: set[str]          # filtro (sem "#", minúsculas). Vazio = tudo
    baixar_midias: bool
    max_bytes: int | None
    tentativas: int
    numerar: bool               # 01_introducao (True) ou introducao (False)
    paralelo: int               # downloads simultâneos
    manter_sessao: bool = True  # False: sessão só em memória
