"""Orquestração do backup de um canal."""

from __future__ import annotations

import asyncio
from collections import Counter
from datetime import datetime
from typing import Callable

from telethon import TelegramClient

from .arquivador import ArquivadorMensagens
from .armazenamento import ArmazenamentoJson
from .autenticacao import Solicitar, autenticar
from .categorias import Classificador, MapaCategorias
from .config import Config
from .escaneador import EscaneadorHistorico
from .midia import BaixadorMidia
from .interface.painel import Painel
from .interface.progresso import Progresso
from .relatorio import RelatorioBackup
from .resolvedor import ResolvedorCanal
from .sistema import ArquivoSessao, ConfiguradorLog
from .texto import Texto
from .trabalhador import Trabalhador


class BackupCanal:
    def __init__(
        self,
        cfg: Config,
        painel: Progresso | None = None,
        solicitar_entrada: Solicitar | None = None,
        ao_autenticar: Callable[[], None] | None = None,
    ):
        self.cfg = cfg
        self.painel = painel or Painel()
        self.solicitar_entrada = solicitar_entrada
        self.ao_autenticar = ao_autenticar
        # Sem "manter sessão", a chave fica só na memória (nada vai para o disco).
        sessao = cfg.sessao if cfg.manter_sessao else None
        self.client = TelegramClient(sessao, cfg.api_id, cfg.api_hash)
        self.contagem: Counter = Counter()
        self.categorias: Counter = Counter()

    async def executar(self) -> None:
        cfg = self.cfg
        inicio = datetime.now()
        nome_canal = cfg.canal
        resolvido = False   # só gera relatório depois que o canal foi encontrado

        try:
            await self._conectar()

            entidade = await ResolvedorCanal(self.client).resolver(cfg.canal)
            nome_canal = getattr(entidade, "title", None) or cfg.canal

            # Tudo do canal fica em <pasta base>/<nome do canal>/
            cfg.saida = cfg.saida / Texto.limpar_nome(nome_canal)
            cfg.saida.mkdir(parents=True, exist_ok=True)
            ConfiguradorLog.configurar(cfg.saida)
            resolvido = True

            print(f"Canal: {nome_canal}")
            if cfg.hashtags:
                print("Filtro: " + ", ".join(f"#{t}" for t in sorted(cfg.hashtags)))
            print("Consultando histórico...\n")

            classificador, total = await self._preparar(entidade)
            await self._baixar_tudo(entidade, classificador, total)

        finally:
            await self._desconectar()

            if resolvido:
                RelatorioBackup(nome_canal, cfg.saida, cfg.hashtags, inicio,
                                self.contagem, self.categorias).finalizar()

    async def _conectar(self) -> None:
        # CLI mantém o fluxo nativo do Telethon. Na GUI, cada etapa é apresentada
        # em uma janela Tkinter, nunca em um prompt no terminal.
        if self.solicitar_entrada is None:
            if self.cfg.telefone:
                await self.client.start(phone=self.cfg.telefone)
            else:
                await self.client.start()
        else:
            await self.client.connect()
            await autenticar(self.client, self.solicitar_entrada, self.cfg.telefone)

        if self.cfg.manter_sessao:
            ArquivoSessao.proteger(self.cfg.sessao)
        if self.ao_autenticar:
            self.ao_autenticar()

    async def _desconectar(self) -> None:
        try:
            # Sessão temporária é encerrada no servidor, para não sobrar um
            # "dispositivo conectado" a cada execução.
            if not self.cfg.manter_sessao and await self.client.is_user_authorized():
                await asyncio.wait_for(self.client.log_out(), 10)
        except Exception:
            self.painel.log("Aviso: não foi possível encerrar a sessão temporária no "
                            "Telegram. Confira em Configurações > Dispositivos.")
        finally:
            await self.client.disconnect()

    async def _preparar(self, entidade) -> tuple[Classificador, int]:
        """1ª passada: escaneia o histórico e monta o classificador."""
        cfg = self.cfg
        res = await EscaneadorHistorico(self.client, entidade).escanear()
        mapa = MapaCategorias.construir([i["texto"] for i in res.indices])

        ArmazenamentoJson.salvar(cfg.saida / "indice_geral.json", mapa)
        ArmazenamentoJson.salvar(cfg.saida / "indices_originais.json", res.indices)

        print(f"\nMensagens: {res.total}")
        print(f"Hashtags mapeadas: {len(mapa)}")
        print("\nIniciando backup...\n")

        return Classificador(mapa, res.albuns, cfg.hashtags), res.total

    async def _baixar_tudo(self, entidade, classificador: Classificador,
                           total: int) -> None:
        """2ª passada: enfileira mensagens e baixa em paralelo."""
        cfg = self.cfg
        print(f"Downloads simultâneos: {cfg.paralelo}\n")

        baixador = BaixadorMidia(cfg, self.painel)
        arquivador = ArquivadorMensagens(cfg, classificador, baixador)

        fila: asyncio.Queue = asyncio.Queue(maxsize=cfg.paralelo * 4)
        trabalhadores = [
            asyncio.create_task(
                Trabalhador(fila, arquivador, classificador, self.painel,
                            self.contagem, self.categorias, total).executar()
            )
            for _ in range(cfg.paralelo)
        ]
        posicao = 0

        try:
            async for msg in self.client.iter_messages(entidade, reverse=True):
                posicao += 1

                # Mensagens de serviço (entrou, fixou mensagem...) não têm conteúdo.
                if msg.action is not None:
                    self.contagem["servico"] += 1
                    continue

                if not classificador.aceita(msg):
                    self.contagem["filtradas"] += 1
                    continue

                await fila.put((posicao, msg))

            await fila.join()

        finally:
            for t in trabalhadores:
                t.cancel()
            await asyncio.gather(*trabalhadores, return_exceptions=True)
            self.painel.limpar()
