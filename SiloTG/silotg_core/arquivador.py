"""Arquivamento de uma mensagem (JSON + mídia) em disco."""

from __future__ import annotations

import json
from pathlib import Path

from .armazenamento import ArmazenamentoJson
from .categorias import Classificador, NomePasta
from .config import Config
from .midia import BaixadorMidia
from .texto import Texto


class ArquivadorMensagens:
    def __init__(self, cfg: Config, classificador: Classificador,
                 baixador: BaixadorMidia):
        self.cfg = cfg
        self.classificador = classificador
        self.baixador = baixador

    def ja_salva(self, caminho: Path) -> bool:
        """True se a mensagem já foi arquivada por completo (permite retomar)."""
        cfg = self.cfg
        if not caminho.exists():
            return False

        try:
            dados = json.loads(caminho.read_text(encoding="utf-8"))
            midia = dados.get("midia")

            if not midia:
                return True

            status = midia.get("status")

            if status == "baixada":
                arquivo = cfg.saida / midia["arquivo"]
                return arquivo.exists() and arquivo.stat().st_size > 0
            if status == "pulada_tamanho":
                return cfg.max_bytes is not None   # sem limite agora? baixa
            if status == "nao_baixada":
                return not cfg.baixar_midias       # agora quer mídia? baixa

            return False

        except (OSError, ValueError, TypeError, KeyError):
            return False

    async def processar(self, msg) -> str:
        categoria = self.classificador.categoria(msg)
        pasta = self.cfg.saida / NomePasta.gerar(categoria, self.cfg.numerar)
        caminho = pasta / "mensagens" / f"{msg.id}.json"

        if self.ja_salva(caminho):
            return "ignorada"

        midia = await self.baixador.baixar(msg, pasta)

        dados = {
            "id": msg.id,
            "data": msg.date.isoformat() if msg.date else None,
            "editada_em": msg.edit_date.isoformat() if msg.edit_date else None,
            "categoria": categoria,
            "hashtags": Texto.extrair_hashtags(msg.message),
            "texto": msg.message or "",
            "texto_markdown": msg.text or "",
            "remetente_id": msg.sender_id,
            "resposta_a": msg.reply_to_msg_id,
            "encaminhada": bool(msg.fwd_from),
            "album": msg.grouped_id,
            "visualizacoes": msg.views,
            "encaminhamentos": msg.forwards,
            "midia": midia,
        }

        ArmazenamentoJson.salvar(caminho, dados)
        return "concluida"
