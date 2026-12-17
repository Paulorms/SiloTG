import asyncio
import unittest

from telethon.tl.types import ChatInvite, ChatInviteAlready

from silotg_core.resolvedor import CanalInacessivel, ResolvedorCanal


class Cliente:
    def __init__(self, resposta=None, erro=None):
        self.resposta, self.erro, self.chamadas = resposta, erro, []

    async def __call__(self, req):
        self.chamadas.append(req)
        if self.erro:
            raise self.erro
        return self.resposta

    async def get_entity(self, canal):
        if canal == "@inexistente":
            raise ValueError("x")
        return f"entidade:{canal}"


class TestResolvedor(unittest.TestCase):
    def run_(self, cli, canal):
        return asyncio.run(ResolvedorCanal(cli).resolver(canal))

    def test_username_publico(self):
        self.assertEqual(self.run_(Cliente(), "@canal"), "entidade:@canal")

    def test_username_inexistente(self):
        with self.assertRaises(CanalInacessivel):
            self.run_(Cliente(), "@inexistente")

    def test_convite_ja_participa(self):
        cli = Cliente(ChatInviteAlready(chat="CHAT"))
        self.assertEqual(self.run_(cli, "https://t.me/+abc123"), "CHAT")
        self.assertEqual(cli.chamadas[0].hash, "abc123")

    def test_convite_nao_participa(self):
        cli = Cliente(object.__new__(ChatInvite))
        with self.assertRaises(CanalInacessivel) as e:
            self.run_(cli, "https://t.me/+abc123")
        self.assertIn("NÃO", str(e.exception))

    def test_convite_invalido(self):
        with self.assertRaises(CanalInacessivel):
            self.run_(Cliente(erro=RuntimeError("expirou")), "https://t.me/+abc")


if __name__ == "__main__":
    unittest.main()
