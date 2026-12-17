"""Ponto de entrada da aplicação."""

from __future__ import annotations

import asyncio
import importlib.util
import logging

from .backup import BackupCanal
from .interface.cli import LinhaDeComando
from .resolvedor import CanalInacessivel

logger = logging.getLogger("silotg")


class SiloTGApp:
    @staticmethod
    def avisar_cryptg() -> None:
        if importlib.util.find_spec("cryptg") is None:
            print("AVISO: a biblioteca 'cryptg' não está instalada, então os downloads\n"
                  "ficam MUITO lentos. Instale com:  pip install cryptg\n")

    def executar(self) -> None:
        cfg = LinhaDeComando().montar_config()
        self.avisar_cryptg()

        try:
            asyncio.run(BackupCanal(cfg).executar())
        except KeyboardInterrupt:
            print("\nExecução interrompida. Rode novamente para continuar de onde parou.")
        except CanalInacessivel as erro:
            print(f"\nERRO: {erro}")
            raise SystemExit(1)
        except Exception:
            logger.exception("Falha na execução.")
            raise
