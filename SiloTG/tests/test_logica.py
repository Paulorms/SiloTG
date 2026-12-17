import asyncio
import json
import tempfile
import unittest
from pathlib import Path

from silotg_core.arquivador import ArquivadorMensagens
from silotg_core.categorias import Classificador, MapaCategorias, NomePasta
from silotg_core.config import Config
from silotg_core.constantes import PASTA_INDICES, SEM_CATEGORIA
from silotg_core.interface.progresso import ProgressoSilencioso
from silotg_core.midia import BaixadorMidia, Midia
from silotg_core.texto import Texto

from .fakes import FakeClient, FakeFile, FakeMsg


def cfg(saida, **kw):
    base = dict(api_id=1, api_hash="h", telefone=None, canal="c", saida=saida,
                sessao="s", hashtags=set(), baixar_midias=True, max_bytes=None,
                tentativas=2, numerar=True, paralelo=2)
    base.update(kw)
    return Config(**base)


class TestTexto(unittest.TestCase):
    def test_hashtags_unicas_minusculas(self):
        self.assertEqual(Texto.extrair_hashtags("#A x #a #B"), ["#a", "#b"])
        self.assertEqual(Texto.extrair_hashtags(None), [])

    def test_limpar_nome(self):
        self.assertEqual(Texto.limpar_nome('a<b>:c'), "a_b__c")
        self.assertEqual(Texto.limpar_nome(" .. "), SEM_CATEGORIA)


class TestCategorias(unittest.TestCase):
    def test_mapa_formato_cabecalho(self):
        mapa = MapaCategorias.construir(["= Cat A =\n#a #b"])
        self.assertEqual(mapa, {"#a": "Cat A", "#b": "Cat A"})

    def test_mapa_formato_titulo(self):
        mapa = MapaCategorias.construir(["1. Intro\n#Block001"])
        self.assertEqual(mapa["#block001"], "1. Intro")

    def test_nome_pasta(self):
        self.assertEqual(NomePasta.gerar("1. Introdução"), "01_introducao")
        self.assertEqual(NomePasta.gerar("1. Introdução", numerar=False), "introducao")
        self.assertEqual(NomePasta.gerar(PASTA_INDICES), PASTA_INDICES)

    def test_classificador(self):
        clf = Classificador({"#a": "Cat"}, {9: "#a"}, {"a"})
        self.assertEqual(clf.categoria(FakeMsg(1, "#a")), "Cat")
        self.assertEqual(clf.categoria(FakeMsg(2, "#a #b")), PASTA_INDICES)
        self.assertEqual(clf.categoria(FakeMsg(3, "nada")), SEM_CATEGORIA)
        self.assertTrue(clf.aceita(FakeMsg(4, "", grouped=9)))   # herda do álbum
        self.assertFalse(clf.aceita(FakeMsg(5, "#z")))


class TestMidia(unittest.TestCase):
    def test_tipo_e_nome(self):
        m = FakeMsg(7, file=FakeFile("v.mp4", 1, "video/mp4"))
        self.assertEqual(Midia.tipo(m), "videos")
        self.assertEqual(Midia.nome_arquivo(m), "7_v.mp4")
        self.assertEqual(Midia.nome_arquivo(FakeMsg(8, file=FakeFile(None, 1, ""))),
                         "8_arquivo.bin")


class TestDownloadEArquivamento(unittest.TestCase):
    def setUp(self):
        self.dir = Path(tempfile.mkdtemp())
        self.cfg = cfg(self.dir)
        self.painel = ProgressoSilencioso()
        self.client = FakeClient()
        self.clf = Classificador({"#a": "Cat"}, {}, set())
        self.arq = ArquivadorMensagens(
            self.cfg, self.clf, BaixadorMidia(self.cfg, self.painel))

    def msg(self, id_, texto, file=None):
        return FakeMsg(id_, texto, file, client=self.client)

    def test_baixa_e_depois_ignora(self):
        m = self.msg(1, "#a", FakeFile("a.pdf", 2500, "application/pdf"))
        self.assertEqual(asyncio.run(self.arq.processar(m)), "concluida")
        self.assertEqual((self.dir / "cat/midias/documentos/1_a.pdf").stat().st_size, 2500)
        dados = json.loads((self.dir / "cat/mensagens/1.json").read_text())
        self.assertEqual(dados["midia"]["status"], "baixada")
        self.assertEqual(asyncio.run(self.arq.processar(m)), "ignorada")

    def test_retoma_de_part(self):
        m = self.msg(2, "#a", FakeFile("b.bin", 2500, "application/octet-stream"))
        destino = self.dir / "cat/midias/documentos/2_b.bin"
        destino.parent.mkdir(parents=True)
        (destino.parent / "2_b.bin.part").write_bytes(b"x" * 1000)
        asyncio.run(self.arq.processar(m))
        self.assertEqual(destino.stat().st_size, 2500)
        self.assertFalse((destino.parent / "2_b.bin.part").exists())

    def test_max_bytes_pula(self):
        c = cfg(self.dir, max_bytes=100)
        arq = ArquivadorMensagens(c, self.clf, BaixadorMidia(c, self.painel))
        m = self.msg(3, "#a", FakeFile("c.bin", 5000, "x/y"))
        asyncio.run(arq.processar(m))
        dados = json.loads((self.dir / "cat/mensagens/3.json").read_text())
        self.assertEqual(dados["midia"]["status"], "pulada_tamanho")

    def test_sem_midia(self):
        c = cfg(self.dir, baixar_midias=False)
        arq = ArquivadorMensagens(c, self.clf, BaixadorMidia(c, self.painel))
        asyncio.run(arq.processar(self.msg(4, "#a", FakeFile("d.bin", 10, "x/y"))))
        dados = json.loads((self.dir / "cat/mensagens/4.json").read_text())
        self.assertEqual(dados["midia"]["status"], "nao_baixada")

    def test_download_incompleto_falha(self):
        class Curto(FakeClient):
            async def iter_download(self, *a, **k):
                yield b"x" * 10
        m = self.msg(5, "#a", FakeFile("e.bin", 500, "x/y"))
        m.client = Curto()
        with self.assertRaises(RuntimeError):
            asyncio.run(self.arq.processar(m))


if __name__ == "__main__":
    unittest.main()
