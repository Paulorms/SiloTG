"""Interações com o sistema de arquivos do usuário."""

from __future__ import annotations

import logging
from pathlib import Path


class Diretorios:
    @staticmethod
    def downloads() -> Path:
        """Pasta de downloads do usuário (respeita 'Transferências' etc. no Linux)."""
        home = Path.home()
        arquivo = home / ".config" / "user-dirs.dirs"

        try:
            for linha in arquivo.read_text(encoding="utf-8").splitlines():
                if linha.startswith("XDG_DOWNLOAD_DIR="):
                    valor = linha.split("=", 1)[1].strip().strip('"')
                    pasta = Path(valor.replace("$HOME", str(home)))
                    if pasta.is_dir():
                        return pasta
        except OSError:
            pass

        return home / "Downloads"


class ArquivoSessao:
    @staticmethod
    def proteger(nome_sessao: str) -> None:
        """O arquivo .session dá acesso à sua conta: só o dono deve ler."""
        try:
            Path(f"{nome_sessao}.session").chmod(0o600)
        except OSError:
            pass


class ConfiguradorLog:
    @staticmethod
    def configurar(saida: Path) -> None:
        pasta = saida / "logs"
        pasta.mkdir(parents=True, exist_ok=True)
        logging.basicConfig(
            filename=pasta / "backup.log",
            level=logging.INFO,
            format="%(asctime)s - %(levelname)s - %(message)s",
            encoding="utf-8",
        )
