import asyncio
import tempfile
import threading
import unittest
from pathlib import Path
from unittest import mock

from silotg_core import backup as modulo
from silotg_core.execucao import Execucao
from silotg_core.interface.progresso import ProgressoSilencioso

from .fakes import FakeClient, FakeFile, FakeMsg
from .test_logica import cfg


class ClienteLento(FakeClient):
    """Entrega o primeiro bloco e trava, como um download no meio."""
    travar = True

    def __init__(self, msgs=()):
        super().__init__(msgs)
        self.no_meio = threading.Semaphore(0)
        self.desconectado = self.saiu = False

    async def iter_download(self, media, offset=0, file_size=None, **kw):
        data = (b"x" * file_size)[offset:]
        yield data[:1000]
        if self.travar:
            self.no_meio.release()
            await asyncio.sleep(3600)
        yield data[1000:]

    async def connect(self): pass
    async def is_user_authorized(self): return True
    async def log_out(self): self.saiu = True
    async def disconnect(self): self.desconectado = True
    async def get_entity(self, canal):
        return type("Canal", (), {"title": "Teste"})()


class TestCancelamento(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.client = ClienteLento()
        for i in (1, 2):
            self.client.msgs.append(
                FakeMsg(i, "", FakeFile(f"{i}.bin", 2500, "x/y"), client=self.client))

    def rodar(self, execucao, manter=True):
        c = cfg(self.dir, canal="@c", manter_sessao=manter)

        async def principal():
            with mock.patch.object(modulo, "TelegramClient", lambda *a: self.client):
                canal = modulo.BackupCanal(c, ProgressoSilencioso(),
                                           solicitar_entrada=mock.AsyncMock())
            await canal.executar()

        resultado = {}
        t = threading.Thread(target=lambda: resultado.update(ok=execucao.executar(principal)))
        t.start()
        return t, resultado

    def test_cancela_preserva_part_e_retoma(self):
        execucao = Execucao()
        with mock.patch("builtins.print"):
            t, resultado = self.rodar(execucao)
            for _ in (1, 2):
                self.assertTrue(self.client.no_meio.acquire(timeout=5))
            execucao.cancelar()
            execucao.cancelar()                      # repetir é inofensivo
            t.join(5)
            self.assertFalse(t.is_alive())
            self.assertFalse(resultado["ok"])
            self.assertTrue(self.client.desconectado)
            parts = list(self.dir.rglob("*.part"))
            self.assertEqual([p.stat().st_size for p in parts], [1000, 1000])
            self.assertFalse(list(self.dir.rglob("mensagens/*.json")))

            self.client.travar = False
            t, resultado = self.rodar(Execucao())
            t.join(5)
        self.assertTrue(resultado["ok"])
        self.assertFalse(list(self.dir.rglob("*.part")))
        self.assertEqual([p.stat().st_size for p in self.dir.rglob("*.bin")], [2500, 2500])

    def test_sessao_temporaria_faz_logout_mesmo_cancelada(self):
        execucao = Execucao()
        with mock.patch("builtins.print"):
            t, _ = self.rodar(execucao, manter=False)
            self.assertTrue(self.client.no_meio.acquire(timeout=5))
            execucao.cancelar()
            t.join(5)
        self.assertTrue(self.client.saiu)
        self.assertTrue(self.client.desconectado)

    def test_cancelar_antes_de_comecar(self):
        execucao = Execucao()
        execucao.cancelar()
        chamada = mock.AsyncMock()
        self.assertFalse(execucao.executar(chamada))
        chamada.assert_not_called()
