"""Painel de progresso no terminal."""

from __future__ import annotations

import shutil
import sys
import time
from collections import deque

from .progresso import Progresso


class Painel(Progresso):
    """
    Uma única linha de status, redesenhada no terminal, que mostra todos os
    downloads em andamento. As demais mensagens passam por log() para não
    se misturarem com essa linha.
    """

    MB = 1024 * 1024

    def __init__(self):
        # id -> [recebido, total, início, amostras recentes]
        self.ativos: dict[int, list] = {}
        self.ativo = sys.stdout.isatty()
        self.ultimo = 0.0
        self.desenhado = False

    def iniciar(self, chave: int, total: int | None, recebido: int = 0) -> None:
        agora = time.monotonic()
        self.ativos[chave] = [recebido, total or 0, agora, deque([(agora, recebido)])]
        self._desenhar(forcar=True)

    def atualizar(self, chave: int, recebido: int, total: int | None = None) -> None:
        item = self.ativos.get(chave)
        if item is None:        # chamada tardia, depois do fim do download
            return
        agora = time.monotonic()
        item[0] = recebido
        if total:
            item[1] = total
        amostras = item[3]
        amostras.append((agora, recebido))
        while len(amostras) > 1 and agora - amostras[0][0] > 4.0:
            amostras.popleft()
        self._desenhar()

    def encerrar(self, chave: int) -> None:
        self.ativos.pop(chave, None)
        self._desenhar(forcar=True)

    def log(self, texto: str) -> None:
        self.limpar()
        print(texto, flush=True)
        self._desenhar(forcar=True)

    def limpar(self) -> None:
        if self.desenhado:
            colunas = shutil.get_terminal_size((80, 20)).columns
            sys.stdout.write("\r" + " " * (colunas - 1) + "\r")
            sys.stdout.flush()
            self.desenhado = False

    def _desenhar(self, forcar: bool = False) -> None:
        if not self.ativo:
            return

        agora = time.monotonic()
        if not forcar and agora - self.ultimo < 0.3:
            return
        self.ultimo = agora

        # Só mostra arquivos de 1 MB ou mais (os pequenos passam rápido).
        grandes = {k: v for k, v in self.ativos.items() if v[1] >= self.MB}
        if not grandes:
            self.limpar()
            return

        velocidade = 0.0
        for recebido, _total, inicio, amostras in grandes.values():
            if len(amostras) >= 2:
                t0, b0 = amostras[0]
                t1, b1 = amostras[-1]
                intervalo = t1 - t0
                if intervalo > 0 and agora - t1 <= 4.0:
                    velocidade += max(0, b1 - b0) / intervalo
        faltam = sum(max(v[1] - v[0], 0) for v in grandes.values())
        if velocidade > 0:
            segundos = int(faltam / velocidade)
            horas, resto = divmod(segundos, 3600)
            tempo = (f"{horas}:{resto // 60:02d}:{resto % 60:02d}" if horas
                     else f"{resto // 60:02d}:{resto % 60:02d}")
        else:
            tempo = "--:--"

        partes = [
            f"ID {k} {min(v[0] / v[1], 1):.0%} ({v[0] / self.MB:.0f}/{v[1] / self.MB:.0f} MB)"
            for k, v in grandes.items()
        ]
        linha = f"  ⬇ {velocidade / self.MB:.1f} MB/s | faltam {tempo} | " + " | ".join(partes)

        colunas = shutil.get_terminal_size((80, 20)).columns
        sys.stdout.write("\r" + linha.ljust(colunas - 1)[: colunas - 1])
        sys.stdout.flush()
        self.desenhado = True
