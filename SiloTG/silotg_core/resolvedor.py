"""Resolução do canal a partir de @username, link público ou convite privado."""

from __future__ import annotations

from telethon import utils
from telethon.tl.functions.messages import CheckChatInviteRequest
from telethon.tl.types import ChatInviteAlready


class CanalInacessivel(Exception):
    """O canal não pôde ser resolvido; a mensagem já explica o que fazer."""


class ResolvedorCanal:
    def __init__(self, client):
        self.client = client

    async def resolver(self, canal: str):
        identificador, eh_convite = utils.parse_username(canal)

        if eh_convite:
            return await self._resolver_convite(identificador, canal)

        try:
            return await self.client.get_entity(canal)
        except ValueError as erro:
            raise CanalInacessivel(
                f'Não encontrei o canal "{canal}". Confira o @username/link '
                "e se a conta usada no login tem acesso a ele."
            ) from erro

    async def _resolver_convite(self, hash_convite: str, canal: str):
        """Link t.me/+HASH ou t.me/joinchat/HASH (canais privados)."""
        try:
            info = await self.client(CheckChatInviteRequest(hash_convite))
        except Exception as erro:
            raise CanalInacessivel(
                f"O link de convite {canal} é inválido ou expirou."
            ) from erro

        if isinstance(info, ChatInviteAlready):
            return info.chat

        raise CanalInacessivel(
            "Este é um link de convite e a conta usada no login ainda NÃO "
            "participa do canal.\n"
            "Entre no canal pelo próprio Telegram (com a mesma conta/telefone "
            "do SiloTG) e rode o comando de novo."
        )
