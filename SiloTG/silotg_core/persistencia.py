"""Configurações, credenciais e sessão da interface gráfica (sem Tkinter)."""

from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path

CHAVES_CREDENCIAIS = ("api_id", "api_hash", "telefone")
SUFIXOS_SESSAO = ("", "-journal", "-wal", "-shm")


class GerenciadorDados:
    """
    Três tipos de dado, apagáveis de forma independente:
    - configurações gerais (pasta de destino, opções de download...);
    - credenciais (API ID, API HASH, telefone), só se "salvar_credenciais";
    - sessão do Telegram (arquivo .session), só se "manter_sessao".
    """

    def __init__(self, config_path: Path | None = None, data_path: Path | None = None,
                 sessoes_antigas: tuple[Path, ...] | None = None):
        home = Path.home()
        self.config_path = config_path or home / ".config" / "silotg" / "config.json"
        self.data_path = data_path or home / ".local" / "share" / "silotg"
        self.sessao = self.data_path / "silotg"          # o Telethon acrescenta ".session"
        if sessoes_antigas is None:
            # O modo terminal grava "silotg.session" na pasta do projeto.
            sessoes_antigas = (Path(__file__).resolve().parent.parent / "silotg",)
        self.bases_sessao = (self.sessao, *sessoes_antigas)

    # ---- configurações ------------------------------------------------
    def carregar(self) -> dict:
        try:
            dados = json.loads(self.config_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            dados = {}
        if not isinstance(dados, dict):
            dados = {}
        # Instalações anteriores salvavam tudo: o padrão continua sendo salvar.
        dados.setdefault("salvar_credenciais", True)
        dados.setdefault("manter_sessao", True)
        return dados

    def _gravar(self, dados: dict) -> None:
        """Escrita atômica; o arquivo nasce legível apenas pelo dono."""
        self.config_path.parent.mkdir(parents=True, exist_ok=True)
        fd, temporario = tempfile.mkstemp(dir=self.config_path.parent, suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as arquivo:
                json.dump(dados, arquivo, ensure_ascii=False, indent=2)
            os.replace(temporario, self.config_path)
        finally:
            Path(temporario).unlink(missing_ok=True)

    def salvar(self, novos: dict) -> None:
        dados = {**self.carregar(), **novos}
        if not dados["salvar_credenciais"]:
            for chave in CHAVES_CREDENCIAIS:
                dados.pop(chave, None)
        self._gravar(dados)

    def apagar_credenciais(self) -> None:
        dados = self.carregar()
        for chave in CHAVES_CREDENCIAIS:
            dados.pop(chave, None)
        self._gravar(dados)
        # Sobras de uma gravação interrompida também podem conter credenciais.
        for sobra in self.config_path.parent.glob("*.tmp"):
            sobra.unlink(missing_ok=True)

    def tem_credenciais_salvas(self) -> bool:
        dados = self.carregar()
        return any(str(dados.get(c, "")).strip() for c in CHAVES_CREDENCIAIS)

    # ---- sessão -------------------------------------------------------
    def sessoes_existentes(self) -> list[Path]:
        return [b for b in self.bases_sessao if Path(f"{b}.session").exists()]

    def estado_sessao(self) -> str:
        """'nenhuma', 'nao_confirmada' (há arquivo) ou 'autenticada'."""
        if not Path(f"{self.sessao}.session").exists():
            return "nenhuma"
        return "autenticada" if self.carregar().get("sessao_autenticada") else "nao_confirmada"

    def remover_sessao(self, tentativas: int = 5, espera: float = 0.2) -> int:
        """Apaga os arquivos de sessão. Não toca em credenciais nem configurações."""
        removidos, falhas = 0, []
        for base in self.bases_sessao:
            for sufixo in SUFIXOS_SESSAO:
                caminho = Path(f"{base}.session{sufixo}")
                for tentativa in range(tentativas):
                    try:
                        caminho.unlink()
                        removidos += 1
                    except FileNotFoundError:
                        pass
                    except OSError as erro:
                        # No Windows, um arquivo ainda aberto não pode ser apagado.
                        if tentativa + 1 < tentativas:
                            time.sleep(espera)
                            continue
                        falhas.append(f"{caminho}: {erro}")
                    break
        self.salvar({"sessao_autenticada": False})
        if falhas:
            raise OSError("Não foi possível remover a sessão (feche outras cópias "
                          "do SiloTG):\n" + "\n".join(falhas))
        return removidos

    def apagar_tudo(self) -> None:
        """Credenciais e sessão. Configurações gerais e backups são preservados."""
        self.apagar_credenciais()
        self.remover_sessao()
