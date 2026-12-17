"""Interface de linha de comando: argumentos -> Config."""

from __future__ import annotations

import argparse
import getpass
import os
from pathlib import Path

from ..config import Config
from ..constantes import VERSAO
from ..sistema import Diretorios
from .banner import Banner


class LinhaDeComando:
    def __init__(self) -> None:
        self.parser = self._criar_parser()

    @staticmethod
    def _criar_parser() -> argparse.ArgumentParser:
        p = argparse.ArgumentParser(
            prog="silotg",
            description="SiloTG - backup e arquivamento de canais do Telegram.",
        )
        p.add_argument("canal", nargs="?", help="Link ou @username do canal")
        p.add_argument("-o", "--saida", default=None,
                       help="Pasta base do backup (padrão: Downloads/SiloTG-Download). "
                            "Dentro dela é criada uma pasta com o nome do canal.")
        p.add_argument("-t", "--hashtag", nargs="+", metavar="TAG",
                       help="Baixar só estas hashtags, SEM o '#' (ex: F1 F2). "
                            "No terminal o '#' inicia um comentário.")
        p.add_argument("--sem-midia", action="store_true",
                       help="Salva apenas as mensagens (JSON), sem baixar arquivos")
        p.add_argument("--max-mb", type=float, default=None,
                       help="Ignora arquivos maiores que N megabytes")
        p.add_argument("--tentativas", type=int, default=3,
                       help="Tentativas por arquivo em caso de erro (padrão: 3)")
        p.add_argument("--paralelo", type=int, default=8,
                       help="Arquivos baixados ao mesmo tempo (padrão: 8, máx: 8)")
        p.add_argument("--sem-numeracao", action="store_true",
                       help="Pastas sem o prefixo numérico (introducao em vez de "
                            "01_introducao)")
        p.add_argument("--sessao", default="silotg",
                       help="Nome do arquivo de sessão (padrão: silotg)")
        p.add_argument("--api-id", default=os.getenv("TELEGRAM_API_ID"),
                       help="Ou variável de ambiente TELEGRAM_API_ID")
        p.add_argument("--api-hash", default=os.getenv("TELEGRAM_API_HASH"),
                       help="Ou variável de ambiente TELEGRAM_API_HASH")
        p.add_argument("--telefone", default=os.getenv("TELEGRAM_PHONE"),
                       help="Ou variável de ambiente TELEGRAM_PHONE")
        p.add_argument("--version", action="version", version=f"SiloTG {VERSAO}")
        return p

    def montar_config(self) -> Config:
        parser = self.parser
        args = parser.parse_args()

        Banner.exibir()

        canal = args.canal or input("Link ou @username do canal: ").strip()
        api_id = args.api_id or input("API_ID: ").strip()
        api_hash = args.api_hash or getpass.getpass("API_HASH (oculto): ").strip()

        if not canal or not str(api_hash).strip():
            parser.error("Canal e API_HASH são obrigatórios.")

        if not str(api_id).strip().isdigit():
            parser.error("API_ID deve ser numérico.")

        if args.max_mb is not None and args.max_mb <= 0:
            parser.error("--max-mb deve ser maior que zero.")

        filtro = {t.lstrip("#").lower() for t in (args.hashtag or []) if t.strip("#")}

        return Config(
            api_id=int(api_id),
            api_hash=api_hash,
            telefone=args.telefone,
            canal=canal,
            saida=(Path(args.saida).expanduser() if args.saida
                   else Diretorios.downloads() / "SiloTG-Download"),
            sessao=args.sessao,
            hashtags=filtro,
            baixar_midias=not args.sem_midia,
            max_bytes=int(args.max_mb * 1024 * 1024) if args.max_mb else None,
            tentativas=max(1, args.tentativas),
            numerar=not args.sem_numeracao,
            paralelo=min(8, max(1, args.paralelo)),
        )
