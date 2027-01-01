"""Fluxos da janela. Ignorado quando não há Tkinter ou tela disponível."""
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

try:
    import tkinter as tk
    tk.Tk().destroy()
    from silotg_core.interface import gui
except Exception:  # sem Tk ou sem display
    gui = None

from silotg_core.persistencia import GerenciadorDados


@unittest.skipIf(gui is None, "Tkinter/display indisponível")
class TestGUI(unittest.TestCase):
    def setUp(self):
        d = Path(tempfile.mkdtemp())
        self.dados = GerenciadorDados(d / "config.json", d / "data", ())
        self.dados.salvar({"api_id": "1", "api_hash": "segredo", "telefone": "+55",
                           "canal": "@c", "saida": str(d / "saida")})
        for nome in ("messagebox", "revogar_sessao"):
            novo = mock.AsyncMock(return_value=True) if nome == "revogar_sessao" else mock.MagicMock()
            p = mock.patch.object(gui, nome, novo)
            setattr(self, nome, p.start())
            self.addCleanup(p.stop)
        self.w = gui.SiloTGWindow(self.dados)
        def fechar():
            self.w.root.after_cancel(self.w._poll_id)
            self.w.root.destroy()
        self.addCleanup(fechar)
        self.girar()

    def girar(self, condicao=lambda: True, limite=5):
        fim = time.time() + limite
        while True:
            self.w.root.update()
            if condicao() or time.time() > fim:
                self.assertTrue(condicao())
                return
            time.sleep(0.02)

    def criar_sessao(self):
        self.dados.data_path.mkdir(exist_ok=True)
        Path(f"{self.dados.sessao}.session").write_bytes(b"k")

    def test_limpar_sessao(self):
        self.criar_sessao()
        self.messagebox.askyesno.return_value = True
        self.w.clear_btn.invoke()
        self.girar(lambda: not self.w.ocupado)
        self.assertFalse(self.dados.sessoes_existentes())
        self.assertEqual(self.w.api_hash.get(), "segredo")
        self.assertTrue(self.dados.tem_credenciais_salvas())
        self.revogar_sessao.assert_awaited_once()

    def test_apagar_tudo_exige_confirmacao(self):
        self.criar_sessao()
        self.messagebox.askyesno.return_value = False
        self.w.delete_btn.invoke()
        self.assertTrue(self.dados.tem_credenciais_salvas())
        self.messagebox.askyesno.return_value = True
        self.w.delete_btn.invoke()
        self.girar(lambda: not self.w.ocupado)
        self.assertFalse(self.dados.tem_credenciais_salvas())
        self.assertFalse(self.dados.sessoes_existentes())
        self.assertEqual(self.w.api_id.get(), "")
        self.assertEqual(self.dados.carregar()["canal"], "@c")

    def test_opcoes_independentes(self):
        self.criar_sessao()
        self.w.chk_credentials.invoke()
        self.assertFalse(self.dados.tem_credenciais_salvas())
        self.assertTrue(self.dados.sessoes_existentes())
        self.w.chk_session.invoke()
        self.girar(lambda: not self.w.ocupado)
        self.assertFalse(self.dados.sessoes_existentes())
        self.w._destruir = lambda: None
        self.w._on_close()
        self.assertNotIn("segredo", self.dados.config_path.read_text(encoding="utf-8"))

    def test_parar_download_restaura_botoes(self):
        class Canal:
            def __init__(self, cfg, **kw): pass
            async def executar(self):
                await gui.asyncio.sleep(3600)

        with mock.patch.object(gui, "BackupCanal", Canal):
            self.w.start_btn.invoke()
            self.assertEqual(str(self.w.clear_btn["state"]), "disabled")
            self.assertEqual(str(self.w.stop_btn["state"]), "normal")
            self.w.stop_btn.invoke()
            self.girar(lambda: not self.w.ocupado)
        self.assertEqual(str(self.w.start_btn["state"]), "normal")
        self.assertEqual(str(self.w.stop_btn["state"]), "disabled")
        self.assertEqual(self.w.status["text"], "Interrompido")

    def test_dialogos_de_autenticacao(self):
        pedidos = []

        class Canal:
            def __init__(self, cfg, solicitar_entrada, **kw):
                self.pedir = solicitar_entrada
            async def executar(self):
                for tipo in ("telefone", "codigo", "senha"):
                    pedidos.append(await self.pedir(tipo, "m", ""))

        with mock.patch.object(gui, "BackupCanal", Canal), \
             mock.patch.object(gui.simpledialog, "askstring",
                               side_effect=["+5599", "123", "abc"]) as dialogo:
            self.w.start_btn.invoke()
            self.girar(lambda: not self.w.ocupado)
        self.assertEqual(pedidos, ["+5599", "123", "abc"])
        self.assertEqual(dialogo.call_args.kwargs["show"], "•")
        self.assertEqual(self.dados.carregar()["telefone"], "+5599")
        self.assertNotIn("abc", self.dados.config_path.read_text(encoding="utf-8"))

    def test_responsividade_e_rolagem(self):
        root = self.w.root
        for tamanho, duas in (("1200x900", True), ("560x440", False)):
            root.geometry(tamanho)
            self.girar(lambda: self.w._layout == duas)
        self.girar(lambda: self.w.scrollbar.winfo_ismapped())
        for botao in (self.w.start_btn, self.w.stop_btn, self.w.delete_btn):
            self.assertLessEqual(botao.winfo_rootx() + botao.winfo_width(),
                                 root.winfo_rootx() + root.winfo_width())
        self.w.canvas.yview_moveto(1)
        self.girar()
        self.assertAlmostEqual(self.w.canvas.yview()[1], 1.0, places=2)
