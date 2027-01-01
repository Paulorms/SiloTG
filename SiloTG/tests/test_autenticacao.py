import asyncio
import unittest
from unittest import mock

from telethon.errors import PhoneCodeInvalidError, SessionPasswordNeededError

from silotg_core.autenticacao import autenticar


class TestAutenticacao(unittest.TestCase):
    def cliente(self, *respostas_login, autorizado=False):
        c = mock.AsyncMock()
        c.is_user_authorized.return_value = autorizado
        c.sign_in.side_effect = list(respostas_login)
        return c

    def test_telefone_codigo_errado_e_2fa(self):
        c = self.cliente(PhoneCodeInvalidError(None), SessionPasswordNeededError(None), None)
        pedir = mock.AsyncMock(side_effect=["+5511", "000", "123", " senha "])
        asyncio.run(autenticar(c, pedir, "+55"))
        self.assertEqual([a.args[0] for a in pedir.await_args_list],
                         ["telefone", "codigo", "codigo", "senha"])
        self.assertEqual(pedir.await_args_list[0].args[2], "+55")      # pré-preenchido
        self.assertEqual(c.sign_in.await_args.kwargs, {"password": " senha "})

    def test_cancelar_dialogo(self):
        c = self.cliente()
        with self.assertRaises(RuntimeError):
            asyncio.run(autenticar(c, mock.AsyncMock(return_value=None), None))
        c.send_code_request.assert_not_awaited()

    def test_ja_autorizado_nao_pergunta(self):
        pedir = mock.AsyncMock()
        asyncio.run(autenticar(self.cliente(autorizado=True), pedir, None))
        pedir.assert_not_awaited()
