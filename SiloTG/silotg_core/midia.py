"""Classificação, nomeação e download de mídias."""

from __future__ import annotations

import asyncio
import logging
import os
from pathlib import Path

from telethon.errors import FileReferenceExpiredError, FloodWaitError, RPCError

from .config import Config
from .constantes import SEM_CATEGORIA, TAMANHO_REQUISICAO
from .interface.progresso import Progresso
from .texto import Texto

logger = logging.getLogger("silotg")


class Midia:
    """Funções puras sobre a mídia de uma mensagem."""

    @staticmethod
    def tipo(msg) -> str:
        if msg.photo:
            return "fotos"
        if msg.video:
            return "videos"
        if msg.voice or msg.audio:
            return "audios"

        mime = (msg.file.mime_type or "").lower() if msg.file else ""
        if mime.startswith("video/"):
            return "videos"
        if mime.startswith("audio/"):
            return "audios"
        if mime.startswith("image/"):
            return "fotos"
        return "documentos"

    @staticmethod
    def nome_arquivo(msg) -> str:
        original = Texto.limpar_nome(msg.file.name, 200) if msg.file.name else ""
        extensao = msg.file.ext or ".bin"

        if not original or original == SEM_CATEGORIA:
            original = "arquivo" + extensao

        # Limita o tamanho preservando a extensão.
        p = Path(original)
        stem = p.stem[: max(1, 100 - len(p.suffix))]
        return f"{msg.id}_{stem}{p.suffix}"


class BaixadorMidia:
    """Baixa a mídia em blocos de até 512 KiB e continua de um .part válido."""

    def __init__(self, cfg: Config, painel: Progresso):
        self.cfg = cfg
        self.painel = painel

    async def baixar(self, msg, pasta: Path) -> dict | None:
        arquivo = msg.file
        if arquivo is None:
            return None

        cfg = self.cfg
        info = {
            "status": "nao_baixada",
            "tipo": Midia.tipo(msg),
            "nome_original": arquivo.name,
            "mime": arquivo.mime_type,
            "tamanho": arquivo.size,
            "arquivo": None,
        }

        if not cfg.baixar_midias:
            return info

        if cfg.max_bytes and arquivo.size and arquivo.size > cfg.max_bytes:
            info["status"] = "pulada_tamanho"
            return info

        destino = pasta / "midias" / info["tipo"] / Midia.nome_arquivo(msg)
        destino.parent.mkdir(parents=True, exist_ok=True)

        if destino.exists() and destino.stat().st_size > 0:
            if not arquivo.size or destino.stat().st_size == arquivo.size:
                info.update(status="baixada", arquivo=str(destino.relative_to(cfg.saida)))
                return info
            logger.warning("Arquivo existente com tamanho divergente; será refeito: %s", destino)
            destino.unlink(missing_ok=True)

        parcial = destino.with_name(destino.name + ".part")
        erros = 0
        atualizacoes_referencia = 0

        while True:
            try:
                offset = parcial.stat().st_size if parcial.exists() else 0
                if arquivo.size and offset > arquivo.size:
                    parcial.unlink(missing_ok=True)
                    offset = 0
                if arquivo.size and offset == arquivo.size:
                    parcial.replace(destino)
                    break

                await self._transferir(msg, arquivo, parcial, offset)
                self._validar(parcial, arquivo)

                parcial.replace(destino)
                break

            except FileReferenceExpiredError:
                # A referência pode expirar enquanto a mensagem aguarda na fila.
                erros += 1
                atualizacoes_referencia += 1
                if erros >= cfg.tentativas:
                    raise

                logger.warning(
                    "Referência de mídia expirada na mensagem %s; "
                    "atualizando (%s/%s)",
                    msg.id, atualizacoes_referencia, cfg.tentativas
                )
                self.painel.log(
                    f"  Mensagem {msg.id}: referência expirada; atualizando..."
                )
                msg, arquivo = await self._renovar_referencia(msg, arquivo, parcial, info)
                await asyncio.sleep(1)

            except FloodWaitError as erro:
                espera = erro.seconds + 2
                logger.warning("FloodWait: aguardando %ss (msg %s)", espera, msg.id)
                self.painel.log(f"  Limite do Telegram. Aguardando {espera}s...")
                await asyncio.sleep(espera)

            except (RPCError, OSError, asyncio.TimeoutError, RuntimeError) as erro:
                erros += 1
                logger.warning("Falha no download da msg %s (%s/%s): %s",
                               msg.id, erros, cfg.tentativas, erro)
                if erros >= cfg.tentativas:
                    # Preserva o .part: uma nova execução poderá continuar do offset.
                    raise
                await asyncio.sleep(2 ** erros)

        info.update(status="baixada", arquivo=str(destino.relative_to(cfg.saida)))
        return info

    async def _transferir(self, msg, arquivo, parcial: Path, offset: int) -> None:
        """Grava os blocos no .part, a partir do byte já existente."""
        self.painel.iniciar(msg.id, arquivo.size, offset)
        recebido = offset
        try:
            # iter_download permite controlar o tamanho das requisições e
            # retomar a partir do byte já gravado no arquivo .part.
            with parcial.open("ab" if offset else "wb") as saida:
                async for bloco in msg.client.iter_download(
                    msg.media,
                    offset=offset,
                    request_size=TAMANHO_REQUISICAO,
                    chunk_size=TAMANHO_REQUISICAO,
                    file_size=arquivo.size or None,
                ):
                    if not bloco:
                        break
                    saida.write(bloco)
                    recebido += len(bloco)
                    self.painel.atualizar(msg.id, recebido, arquivo.size)
                saida.flush()
                os.fsync(saida.fileno())
        finally:
            self.painel.encerrar(msg.id)

    @staticmethod
    def _validar(parcial: Path, arquivo) -> None:
        tamanho_final = parcial.stat().st_size if parcial.exists() else 0
        if arquivo.size and tamanho_final != arquivo.size:
            raise RuntimeError(
                f"download incompleto: {tamanho_final} de {arquivo.size} bytes"
            )
        if tamanho_final <= 0:
            raise RuntimeError("download não retornou dados")

    @staticmethod
    async def _renovar_referencia(msg, arquivo, parcial: Path, info: dict):
        """Busca a mensagem de novo para obter uma file_reference válida."""
        chat = await msg.get_input_chat()
        mensagem_atualizada = await msg.client.get_messages(chat, ids=msg.id)

        if not mensagem_atualizada or not mensagem_atualizada.media:
            raise RuntimeError(
                f"não foi possível recuperar a mídia da mensagem {msg.id}; "
                "ela pode ter sido removida ou ser autodestrutiva"
            )

        arquivo_atualizado = mensagem_atualizada.file
        if arquivo_atualizado is None:
            raise RuntimeError(
                f"a mensagem {msg.id} não possui mais um arquivo disponível"
            )

        # Não mistura bytes de mídias diferentes caso a mensagem tenha sido editada.
        id_antigo = getattr(arquivo, "id", None)
        id_novo = getattr(arquivo_atualizado, "id", None)
        if id_antigo is not None and id_novo is not None and id_antigo != id_novo:
            parcial.unlink(missing_ok=True)
            logger.warning(
                "A mídia da mensagem %s mudou; reiniciando o arquivo parcial.",
                msg.id
            )

        info.update(
            tipo=Midia.tipo(mensagem_atualizada),
            nome_original=arquivo_atualizado.name,
            mime=arquivo_atualizado.mime_type,
            tamanho=arquivo_atualizado.size,
        )
        return mensagem_atualizada, arquivo_atualizado
