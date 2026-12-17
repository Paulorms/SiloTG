"""1ª passada: leitura leve do histórico do canal."""

from __future__ import annotations

from dataclasses import dataclass, field

from .texto import Texto


@dataclass
class ResultadoEscaneamento:
    total: int = 0
    indices: list[dict] = field(default_factory=list)
    albuns: dict[int, str] = field(default_factory=dict)


class EscaneadorHistorico:
    """
    Coleta só as mensagens-índice e as hashtags dos álbuns, sem baixar nada
    e sem manter o canal inteiro na memória.
    """

    def __init__(self, client, entidade):
        self.client = client
        self.entidade = entidade

    async def escanear(self) -> ResultadoEscaneamento:
        res = ResultadoEscaneamento()

        async for msg in self.client.iter_messages(self.entidade, reverse=True):
            res.total += 1
            tags = Texto.extrair_hashtags(msg.message)

            if len(tags) > 1:
                res.indices.append({
                    "id": msg.id,
                    "data": msg.date.isoformat() if msg.date else None,
                    "texto": msg.message or "",
                })
            elif len(tags) == 1 and msg.grouped_id:
                res.albuns.setdefault(msg.grouped_id, tags[0])

            if res.total % 500 == 0:
                print(f"  ...{res.total} mensagens lidas", flush=True)

        return res
