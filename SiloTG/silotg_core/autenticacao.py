"""Login e logout do Telegram sem nenhum prompt de terminal."""

from __future__ import annotations

import asyncio
from typing import Awaitable, Callable

from telethon import TelegramClient
from telethon.errors import (
    PasswordHashInvalidError,
    PhoneCodeEmptyError,
    PhoneCodeInvalidError,
    PhoneNumberInvalidError,
    SessionPasswordNeededError,
)

# (tipo, mensagem, valor_inicial) -> texto digitado, ou None se cancelado.
# tipo: "telefone", "codigo" ou "senha".
Solicitar = Callable[[str, str, str], Awaitable["str | None"]]

TENTATIVAS = 3


async def _perguntar(solicitar: Solicitar, tipo: str, mensagem: str, inicial: str = "") -> str:
    valor = await solicitar(tipo, mensagem, inicial)
    if tipo != "senha" and valor is not None:
        valor = valor.strip()               # a senha 2FA pode ter espaços
    if not valor:
        raise RuntimeError("Autenticação cancelada pelo usuário.")
    return valor


async def autenticar(client, solicitar: Solicitar, telefone: str | None) -> None:
    """Conduz telefone -> código -> senha 2FA. O client já deve estar conectado."""
    if await client.is_user_authorized():
        return

    mensagem = "Confirme seu número de telefone com código do país (ex.: +55...)."
    for tentativa in range(TENTATIVAS):
        telefone = await _perguntar(solicitar, "telefone", mensagem, telefone or "")
        try:
            enviado = await client.send_code_request(telefone)
            break
        except PhoneNumberInvalidError:
            if tentativa + 1 == TENTATIVAS:
                raise
            mensagem = "Número inválido. Digite novamente, com código do país."

    mensagem = "Digite o código de login enviado pelo Telegram."
    for tentativa in range(TENTATIVAS):
        codigo = await _perguntar(solicitar, "codigo", mensagem)
        try:
            await client.sign_in(phone=telefone, code=codigo,
                                 phone_code_hash=enviado.phone_code_hash)
            return
        except SessionPasswordNeededError:
            break
        except (PhoneCodeInvalidError, PhoneCodeEmptyError):
            if tentativa + 1 == TENTATIVAS:
                raise
            mensagem = "Código incorreto. Digite novamente."

    mensagem = "Digite a senha de verificação em duas etapas do Telegram."
    for tentativa in range(TENTATIVAS):
        senha = await _perguntar(solicitar, "senha", mensagem)
        try:
            await client.sign_in(password=senha)
            return
        except PasswordHashInvalidError:
            if tentativa + 1 == TENTATIVAS:
                raise
            mensagem = "Senha incorreta. Digite novamente."


async def revogar_sessao(sessao: str, api_id: int, api_hash: str, limite: float = 15) -> bool:
    """Encerra a sessão também no servidor. True se o Telegram confirmou."""
    client = None

    async def sair() -> bool:
        await client.connect()
        if not await client.is_user_authorized():
            return False
        return await client.log_out()

    try:
        client = TelegramClient(sessao, api_id, api_hash)
        return await asyncio.wait_for(sair(), limite)
    except Exception:
        return False
    finally:
        if client is not None:
            try:
                await client.disconnect()
            except Exception:
                pass
