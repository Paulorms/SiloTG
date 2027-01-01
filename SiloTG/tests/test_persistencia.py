import json
import tempfile
import unittest
from pathlib import Path

from silotg_core.persistencia import GerenciadorDados

CREDS = {"api_id": "1", "api_hash": "segredo", "telefone": "+55"}
GERAIS = {"saida": "/x", "paralelo": 4, "sem_midia": True, "canal": "@c"}


class TestPersistencia(unittest.TestCase):
    def setUp(self):
        d = Path(tempfile.mkdtemp())
        self.g = GerenciadorDados(d / "cfg/config.json", d / "data", (d / "projeto/silotg",))
        self.g.data_path.mkdir()
        (d / "projeto").mkdir()

    def criar_sessao(self):
        for base in self.g.bases_sessao:
            for s in ("", "-journal", "-wal", "-shm"):
                Path(f"{base}.session{s}").write_bytes(b"k")

    def assert_gerais(self):
        dados = self.g.carregar()
        for k, v in GERAIS.items():
            self.assertEqual(dados[k], v)

    def test_salva_e_carrega(self):
        self.g.salvar({**CREDS, **GERAIS})
        self.assertEqual(self.g.carregar()["api_hash"], "segredo")
        self.assertTrue(self.g.tem_credenciais_salvas())

    def test_desativar_credenciais_remove_e_nao_regrava(self):
        self.g.salvar({**CREDS, **GERAIS})
        self.criar_sessao()
        self.g.salvar({"salvar_credenciais": False})
        self.g.salvar(CREDS)
        self.assertNotIn("segredo", self.g.config_path.read_text(encoding="utf-8"))
        self.assertTrue(self.g.sessoes_existentes())          # independente da sessão
        self.assert_gerais()

    def test_limpar_sessao_preserva_credenciais(self):
        self.g.salvar({**CREDS, **GERAIS, "sessao_autenticada": True})
        self.criar_sessao()
        self.assertEqual(self.g.estado_sessao(), "autenticada")
        self.assertEqual(self.g.remover_sessao(), 8)
        self.assertEqual(self.g.estado_sessao(), "nenhuma")
        self.assertFalse(self.g.sessoes_existentes())
        self.assertEqual(self.g.carregar()["api_hash"], "segredo")
        self.assert_gerais()

    def test_arquivo_de_sessao_sozinho_nao_significa_autenticado(self):
        self.criar_sessao()
        self.assertEqual(self.g.estado_sessao(), "nao_confirmada")

    def test_apagar_tudo(self):
        self.g.salvar({**CREDS, **GERAIS})
        self.criar_sessao()
        self.g.apagar_tudo()
        self.assertFalse(self.g.tem_credenciais_salvas())
        self.assertFalse(self.g.sessoes_existentes())
        self.assert_gerais()

    def test_config_antiga_ou_corrompida(self):
        self.g.config_path.parent.mkdir(parents=True)
        self.g.config_path.write_text(json.dumps(CREDS), encoding="utf-8")
        self.assertTrue(self.g.carregar()["manter_sessao"])
        self.g.config_path.write_text("[1", encoding="utf-8")
        self.assertTrue(self.g.carregar()["salvar_credenciais"])
