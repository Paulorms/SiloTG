"""Persistência de arquivos JSON."""

from __future__ import annotations

from pathlib import Path
import json


class ArmazenamentoJson:
    @staticmethod
    def salvar(caminho: Path, dados) -> None:
        """Escrita atômica: nunca deixa um JSON pela metade."""
        caminho.parent.mkdir(parents=True, exist_ok=True)
        temporario = caminho.with_name(caminho.name + ".tmp")
        temporario.write_text(
            json.dumps(dados, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporario.replace(caminho)
