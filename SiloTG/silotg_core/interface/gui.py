"""Interface gráfica do SiloTG (Tkinter, sem dependências adicionais)."""
from __future__ import annotations

import asyncio
import contextlib
import io
import queue
import sys
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox, simpledialog, ttk

from ..autenticacao import revogar_sessao
from ..backup import BackupCanal
from ..config import Config
from ..constantes import VERSAO
from ..execucao import Execucao
from ..persistencia import CHAVES_CREDENCIAIS, GerenciadorDados
from ..sistema import Diretorios
from .progresso import Progresso

FUNDO, CARTAO, BORDA = "#080b12", "#0d1420", "#1c2a40"
TEXTO, APAGADO, VERDE, AMARELO, AZUL, VERMELHO = (
    "#cbd5e1", "#9aa9bf", "#4ade80", "#fbbf24", "#60a5fa", "#f87171")

LARGURA_MAXIMA = 1200      # o conteúdo fica centralizado além disso
LARGURA_DUAS_COLUNAS = 920

DIALOGOS = {
    "telefone": ("Autenticação do Telegram", None),
    "codigo": ("Código do Telegram", None),
    "senha": ("Verificação em duas etapas", "•"),
}


class ProgressoGUI(Progresso):
    def __init__(self, eventos: queue.Queue):
        self.eventos = eventos

    def iniciar(self, chave: int, total: int | None, recebido: int = 0) -> None:
        verbo = "retomado" if recebido else "iniciado"
        self.eventos.put(("log", f"Download {verbo}: mensagem {chave}"))

    def atualizar(self, chave: int, recebido: int, total: int | None = None) -> None:
        pass

    def encerrar(self, chave: int) -> None:
        pass

    def log(self, texto: str) -> None:
        self.eventos.put(("log", texto))

    def limpar(self) -> None:
        pass


class _QueueWriter(io.TextIOBase):
    def __init__(self, eventos: queue.Queue):
        self.eventos = eventos
        self.buffer = ""

    def write(self, texto: str) -> int:
        self.buffer += texto
        while "\n" in self.buffer:
            linha, self.buffer = self.buffer.split("\n", 1)
            if linha.strip():
                self.eventos.put(("log", linha))
        return len(texto)

    def flush(self) -> None:
        if self.buffer.strip():
            self.eventos.put(("log", self.buffer))
        self.buffer = ""


def _identificar_no_windows():
    """Faz a barra de tarefas usar o ícone do SiloTG, e não o do Python."""
    if sys.platform == "win32":
        with contextlib.suppress(Exception):
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("SiloTG")


class SiloTGWindow:
    def __init__(self, dados: GerenciadorDados | None = None):
        self.dados = dados or GerenciadorDados()
        self.dados.data_path.mkdir(parents=True, exist_ok=True)
        self.saved = self.dados.carregar()
        self.eventos: queue.Queue = queue.Queue()
        self.execucao: Execucao | None = None
        self.thread: threading.Thread | None = None
        self.ocupado = False          # backup ou remoção de sessão em andamento
        self.fechando = False
        self._editing_credentials: set[str] = set()
        self._layout = None

        _identificar_no_windows()
        self.root = tk.Tk(className="SiloTG")
        self.root.title("SiloTG")
        self._aplicar_icone()
        self.root.configure(bg=FUNDO)
        self._style()
        self._build()
        self._posicionar_janela()
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        self._poll_id = self.root.after(120, self._poll_events)

    # ------------------------------------------------------------ janela
    def _aplicar_icone(self):
        pasta = Path(__file__).resolve().parents[2] / "icones"
        try:
            self._icone = tk.PhotoImage(master=self.root, file=str(pasta / "silotg.png"))
            self.root.iconphoto(True, self._icone)
            if sys.platform == "win32":
                self.root.iconbitmap(default=str(pasta / "silotg.ico"))
        except tk.TclError:
            pass                        # sem ícone, o programa funciona igual

    def _posicionar_janela(self):
        """Centraliza e maximiza. A posição centralizada vale ao restaurar."""
        self.root.update_idletasks()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        largura, altura = min(1100, sw - 80), min(820, sh - 120)
        x, y = max(0, (sw - largura) // 2), max(0, (sh - altura) // 2)
        self.root.geometry(f"{largura}x{altura}+{x}+{y}")
        self.root.minsize(min(520, sw), min(420, sh))
        self._maximizar()

    def _maximizar(self):
        try:
            self.root.state("zoomed")                  # Windows
        except tk.TclError:
            try:
                self.root.attributes("-zoomed", True)  # Linux/X11
            except tk.TclError:
                sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
                self.root.geometry(f"{sw}x{sh}+0+0")

    def _style(self):
        style = ttk.Style(self.root)
        style.theme_use("clam")
        style.configure("TEntry", fieldbackground="#111827", foreground="#e5e7eb",
                        insertcolor="#e5e7eb", bordercolor="#263247", padding=7)
        style.configure("TCombobox", fieldbackground="#111827", foreground="#e5e7eb",
                        background="#17243a", arrowcolor="#dbeafe", padding=6)
        style.map("TCombobox", fieldbackground=[("readonly", "#111827")],
                  foreground=[("readonly", "#e5e7eb")])
        style.configure("TButton", background="#17243a", foreground="#dbeafe",
                        padding=(12, 8), borderwidth=0)
        style.map("TButton", background=[("disabled", "#121722"), ("active", "#223858")],
                  foreground=[("disabled", "#5b677a")])
        for nome, cor, ativa in (("Go", "#1677ff", "#3288ff"),
                                 ("Stop", "#b45309", "#d97706"),
                                 ("Danger", "#991b1b", "#b91c1c")):
            style.configure(f"{nome}.TButton", background=cor, foreground="white",
                            font=("TkDefaultFont", 10, "bold"))
            style.map(f"{nome}.TButton",
                      background=[("disabled", "#263247"), ("active", ativa)])
        style.configure("TCheckbutton", background=CARTAO, foreground=TEXTO)
        style.map("TCheckbutton", background=[("active", CARTAO)],
                  foreground=[("disabled", "#5b677a"), ("active", "#ffffff")])

    # ------------------------------------------------------------ montagem
    def _build(self):
        shell = tk.Frame(self.root, bg=FUNDO)
        shell.pack(fill="both", expand=True)
        shell.grid_rowconfigure(0, weight=1)
        shell.grid_columnconfigure(0, weight=1)
        self.canvas = tk.Canvas(shell, bg=FUNDO, highlightthickness=0, bd=0,
                                yscrollincrement=20)
        self.scrollbar = ttk.Scrollbar(shell, orient="vertical", command=self.canvas.yview)
        self.canvas.configure(yscrollcommand=self.scrollbar.set)
        self.canvas.grid(row=0, column=0, sticky="nsew")
        self.scrollbar.grid(row=0, column=1, sticky="ns")

        self.inner = tk.Frame(self.canvas, bg=FUNDO, padx=22, pady=16)
        self.window_id = self.canvas.create_window((0, 0), window=self.inner, anchor="n")
        self.canvas.bind("<Configure>", lambda e: self._ajustar())
        self.inner.bind("<Configure>", lambda e: self._ajustar())
        for evento in ("<MouseWheel>", "<Button-4>", "<Button-5>"):
            self.root.bind_all(evento, self._rolar)
        self.root.bind_all("<FocusIn>", self._mostrar_foco)

        header = tk.Frame(self.inner, bg=FUNDO)
        header.pack(fill="x", pady=(0, 12))
        tk.Label(header, text="SILO", bg=FUNDO, fg="#2684ff",
                 font=("TkDefaultFont", 28, "bold")).pack(side="left")
        tk.Label(header, text="It's all about work and obsession.", bg=FUNDO,
                 fg="#8b98aa").pack(side="left", padx=(14, 0), pady=(12, 0))

        self._criar_variaveis()
        self.cartoes = tk.Frame(self.inner, bg=FUNDO)
        self.cartoes.pack(fill="x")
        self.cartao_conta = self._cartao("CONTA DO TELEGRAM")
        self.cartao_backup = self._cartao("BACKUP")
        self._montar_conta(self.cartao_conta)
        self._montar_backup(self.cartao_backup)
        self._montar_acoes()
        self._montar_log()
        self._refresh_credential_rows()
        self._refresh_data_status()

    def _criar_variaveis(self):
        s = self.saved
        texto = lambda chave, padrao="": tk.StringVar(self.root, value=str(s.get(chave, padrao)))
        self.channel = texto("canal")
        self.api_id = texto("api_id")
        self.api_hash = texto("api_hash")
        self.phone = texto("telefone")
        self.output = texto("saida", Diretorios.downloads() / "SiloTG-Download")
        self.tags = texto("hashtags")
        self.parallel = texto("paralelo", 8)
        self.max_mb = texto("max_mb")
        self.no_media = tk.BooleanVar(self.root, value=bool(s.get("sem_midia")))
        self.no_number = tk.BooleanVar(self.root, value=bool(s.get("sem_numeracao")))
        self.save_credentials = tk.BooleanVar(self.root, value=bool(s["salvar_credenciais"]))
        self.keep_session = tk.BooleanVar(self.root, value=bool(s["manter_sessao"]))
        self.credential_vars = {"api_id": self.api_id, "api_hash": self.api_hash,
                                "telefone": self.phone}

    def _cartao(self, titulo):
        cartao = tk.Frame(self.cartoes, bg=CARTAO, highlightbackground=BORDA,
                          highlightthickness=1, padx=18, pady=12)
        cartao.grid_columnconfigure(0, weight=1, uniform="col")
        cartao.grid_columnconfigure(1, weight=1, uniform="col")
        tk.Label(cartao, text=titulo, bg=CARTAO, fg=AZUL,
                 font=("TkDefaultFont", 10, "bold")).grid(row=0, column=0, columnspan=2, sticky="w")
        return cartao

    def _label(self, parent, text, row, col=0, colspan=1):
        tk.Label(parent, text=text, bg=CARTAO, fg=APAGADO, anchor="w",
                 font=("TkDefaultFont", 9)).grid(row=row, column=col, columnspan=colspan,
                                                 sticky="w", pady=(8, 3))

    def _montar_conta(self, c):
        self.credential_widgets = {}
        for linha, (chave, rotulo) in enumerate((
                ("api_id", "API ID"), ("api_hash", "API HASH"),
                ("telefone", "TELEFONE (confirmado no login)"))):
            self._label(c, rotulo, 1 + linha * 2, colspan=2)
            self._credential_row(c, chave, 2 + linha * 2, secret=chave == "api_hash")

        self.chk_credentials = ttk.Checkbutton(
            c, text="Salvar credenciais (API ID, API HASH e telefone)",
            variable=self.save_credentials, command=self._toggle_save_credentials)
        self.chk_credentials.grid(row=7, column=0, columnspan=2, sticky="w", pady=(12, 2))
        self.chk_session = ttk.Checkbutton(
            c, text="Manter sessão do Telegram", variable=self.keep_session,
            command=self._toggle_keep_session)
        self.chk_session.grid(row=8, column=0, columnspan=2, sticky="w", pady=2)

        self.credentials_status = tk.Label(c, bg=CARTAO, anchor="w", justify="left")
        self.credentials_status.grid(row=9, column=0, columnspan=2, sticky="ew", pady=(8, 0))
        self.session_status = tk.Label(c, bg=CARTAO, anchor="w", justify="left")
        self.session_status.grid(row=10, column=0, columnspan=2, sticky="ew", pady=(2, 8))

        self.clear_btn = ttk.Button(c, text="Limpar sessão", command=self._clear_session)
        self.clear_btn.grid(row=11, column=0, sticky="ew", padx=(0, 4))
        self.delete_btn = ttk.Button(c, text="Apagar todos os dados", style="Danger.TButton",
                                     command=self._delete_all)
        self.delete_btn.grid(row=11, column=1, sticky="ew", padx=(4, 0))

    def _montar_backup(self, c):
        self._label(c, "CANAL / LINK DO TELEGRAM", 1, colspan=2)
        ttk.Entry(c, textvariable=self.channel).grid(row=2, column=0, columnspan=2, sticky="ew")

        self._label(c, "PASTA DE DESTINO", 3, colspan=2)
        pasta = tk.Frame(c, bg=CARTAO)
        pasta.grid(row=4, column=0, columnspan=2, sticky="ew")
        pasta.grid_columnconfigure(0, weight=1)
        ttk.Entry(pasta, textvariable=self.output, width=10).grid(row=0, column=0, sticky="ew")
        ttk.Button(pasta, text="Selecionar", command=self._choose_folder).grid(
            row=0, column=1, padx=(8, 0))

        self._label(c, "HASHTAGS (opcional, sem #)", 5)
        self._label(c, "LIMITE POR ARQUIVO, MB (opcional)", 5, 1)
        ttk.Entry(c, textvariable=self.tags, width=10).grid(row=6, column=0, sticky="ew", padx=(0, 4))
        ttk.Entry(c, textvariable=self.max_mb, width=10).grid(row=6, column=1, sticky="ew", padx=(4, 0))

        self._label(c, "DOWNLOADS SIMULTÂNEOS", 7, colspan=2)
        ttk.Combobox(c, textvariable=self.parallel, values=[str(n) for n in range(1, 9)],
                     state="readonly", width=6).grid(row=8, column=0, sticky="w")
        ttk.Checkbutton(c, text="Salvar apenas mensagens (sem mídias)",
                        variable=self.no_media).grid(row=9, column=0, columnspan=2,
                                                     sticky="w", pady=(10, 2))
        ttk.Checkbutton(c, text="Não numerar pastas", variable=self.no_number).grid(
            row=10, column=0, columnspan=2, sticky="w", pady=2)

    def _montar_acoes(self):
        self.actions = tk.Frame(self.inner, bg=FUNDO)
        self.actions.pack(fill="x", pady=(12, 0))
        self.start_btn = ttk.Button(self.actions, text="Iniciar backup", style="Go.TButton",
                                    command=self._start)
        self.stop_btn = ttk.Button(self.actions, text="Parar download", style="Stop.TButton",
                                   command=self._stop, state="disabled")
        self.save_btn = ttk.Button(self.actions, text="Salvar configurações",
                                   command=self._save_current_settings)
        self.status = tk.Label(self.inner, text="Configurações carregadas", bg=FUNDO,
                               fg=APAGADO, anchor="w")
        self.status.pack(fill="x", pady=(8, 0))

    def _montar_log(self):
        tk.Label(self.inner, text="ATIVIDADE", bg=FUNDO, fg=APAGADO,
                 font=("TkDefaultFont", 9, "bold")).pack(anchor="w", pady=(6, 5))
        tk.Label(self.inner, text=f"SiloTG {VERSAO}", bg=FUNDO, fg="#536176",
                 font=("TkDefaultFont", 8)).pack(side="bottom", anchor="e", pady=(6, 0))
        quadro = tk.Frame(self.inner, bg="#0a101a", highlightbackground=BORDA,
                          highlightthickness=1)
        quadro.pack(fill="both", expand=True)
        self.log = tk.Text(quadro, height=7, width=20, bg="#0a101a", fg="#c4d0df",
                           relief="flat", padx=12, pady=10, wrap="word",
                           font=("TkFixedFont", 9), state="disabled")
        barra = ttk.Scrollbar(quadro, command=self.log.yview)
        self.log.configure(yscrollcommand=barra.set)
        barra.pack(side="right", fill="y")
        self.log.pack(side="left", fill="both", expand=True)

    # ------------------------------------------------------------ layout
    def _ajustar(self):
        """Recalcula largura, colunas e área de rolagem."""
        largura_canvas, altura_canvas = self.canvas.winfo_width(), self.canvas.winfo_height()
        if largura_canvas <= 1:
            return
        largura = min(largura_canvas, LARGURA_MAXIMA)
        duas = largura >= LARGURA_DUAS_COLUNAS
        if duas != self._layout:
            self._layout = duas
            self._organizar(duas)
        for rotulo in (self.credentials_status, self.session_status):
            rotulo.configure(wraplength=(largura // 2 if duas else largura) - 90)

        altura = max(self.inner.winfo_reqheight(), altura_canvas)
        self.canvas.itemconfigure(self.window_id, width=largura, height=altura)
        self.canvas.coords(self.window_id, largura_canvas // 2, 0)
        self.canvas.configure(scrollregion=(0, 0, largura_canvas, altura))
        if altura > altura_canvas:
            self.scrollbar.grid()
        else:
            self.scrollbar.grid_remove()
            self.canvas.yview_moveto(0)

    def _organizar(self, duas: bool):
        for cartao in (self.cartao_conta, self.cartao_backup):
            cartao.grid_forget()
        self.cartoes.grid_columnconfigure(0, weight=1, uniform="cartao")
        self.cartoes.grid_columnconfigure(1, weight=1 if duas else 0,
                                          uniform="cartao" if duas else "")
        if duas:
            self.cartao_conta.grid(row=0, column=0, sticky="nsew", padx=(0, 6))
            self.cartao_backup.grid(row=0, column=1, sticky="nsew", padx=(6, 0))
        else:
            self.cartao_conta.grid(row=0, column=0, sticky="ew")
            self.cartao_backup.grid(row=1, column=0, sticky="ew", pady=(10, 0))
        for i, botao in enumerate((self.start_btn, self.stop_btn, self.save_btn)):
            botao.grid(row=0, column=i, sticky="ew", padx=(0 if i == 0 else 8, 0))
            self.actions.grid_columnconfigure(i, weight=1)

    def _rolar(self, event):
        widget = event.widget
        # O log e os diálogos têm rolagem própria.
        if isinstance(widget, str) or widget is self.log or widget.winfo_toplevel() is not self.root:
            return
        if self.inner.winfo_height() <= self.canvas.winfo_height():
            return
        sobe = getattr(event, "num", None) == 4 or getattr(event, "delta", 0) > 0
        self.canvas.yview_scroll(-3 if sobe else 3, "units")

    def _mostrar_foco(self, event):
        """Ao navegar com Tab, rola até o controle que recebeu o foco."""
        widget = event.widget
        if isinstance(widget, str) or widget in (self.root, self.log):
            return
        if widget.winfo_toplevel() is not self.root or not str(widget).startswith(str(self.inner)):
            return
        total = self.inner.winfo_height()
        visivel = self.canvas.winfo_height()
        if total <= visivel:
            return
        topo = widget.winfo_rooty() - self.inner.winfo_rooty()
        atual = self.canvas.canvasy(0)
        if topo < atual or topo + widget.winfo_height() > atual + visivel:
            self.canvas.yview_moveto(max(0, topo - visivel // 3) / total)

    # ------------------------------------------------------------ credenciais
    def _credential_row(self, parent, key, row, secret=False):
        container = tk.Frame(parent, bg=CARTAO)
        container.grid(row=row, column=0, columnspan=2, sticky="ew")
        container.grid_columnconfigure(0, weight=1)
        entry = ttk.Entry(container, textvariable=self.credential_vars[key],
                          show="•" if secret else "")
        status = tk.Label(container, text="✓ Salvo neste computador", bg=CARTAO, fg=VERDE, anchor="w")
        button = ttk.Button(container, text="Alterar",
                            command=lambda: self._toggle_credential(key))
        self.credential_widgets[key] = (entry, status, button)

    def _refresh_credential_rows(self):
        for key, (entry, status, button) in self.credential_widgets.items():
            for widget in (entry, status, button):
                widget.grid_forget()
            valor = self.credential_vars[key].get().strip()
            salvo = str(self.saved.get(key, "")).strip()
            if key in self._editing_credentials:
                entry.grid(row=0, column=0, sticky="ew")
                button.configure(text="Cancelar")
                button.grid(row=0, column=1, padx=(8, 0))
            elif valor and valor == salvo:
                status.grid(row=0, column=0, sticky="ew", ipady=5)
                button.configure(text="Alterar")
                button.grid(row=0, column=1, padx=(8, 0))
            else:
                entry.grid(row=0, column=0, sticky="ew")

    def _toggle_credential(self, key):
        if key in self._editing_credentials:
            self.credential_vars[key].set(str(self.saved.get(key, "")))
            self._editing_credentials.remove(key)
        else:
            self._editing_credentials.add(key)
        self._refresh_credential_rows()

    def _refresh_data_status(self):
        if self.dados.tem_credenciais_salvas():
            self.credentials_status.configure(
                text="Credenciais: salvas neste computador (não significa estar conectado).", fg=VERDE)
        else:
            self.credentials_status.configure(text="Credenciais: nenhuma salva.", fg=AMARELO)
        texto, cor = {
            "autenticada": ("Sessão: autenticada na última conexão.", VERDE),
            "nao_confirmada": ("Sessão: há um arquivo local, ainda sem login confirmado.", AMARELO),
            "nenhuma": ("Sessão: nenhuma. O login será pedido na próxima conexão.", AMARELO),
        }[self.dados.estado_sessao()]
        self.session_status.configure(text=texto, fg=cor)

    def _toggle_save_credentials(self):
        try:
            if self.save_credentials.get():
                self._persistir()
                self._write_log("Salvamento de credenciais ativado.")
            else:
                self.dados.salvar({"salvar_credenciais": False})
                self.dados.apagar_credenciais()
                self.saved = self.dados.carregar()
                # Os campos continuam preenchidos apenas enquanto a janela estiver aberta.
                self._editing_credentials.clear()
                self._write_log("Credenciais removidas do computador.")
        except (OSError, ValueError) as exc:
            messagebox.showerror("Erro", f"Não foi possível atualizar as credenciais: {exc}")
        self._refresh_credential_rows()
        self._refresh_data_status()

    def _toggle_keep_session(self):
        manter = self.keep_session.get()
        try:
            self.dados.salvar({"manter_sessao": manter})
            self.saved = self.dados.carregar()
        except OSError as exc:
            messagebox.showerror("Erro", f"Não foi possível salvar a opção: {exc}")
            return
        if manter:
            self._write_log("A sessão do Telegram será mantida após o próximo login.")
        elif self.dados.sessoes_existentes():
            self._remover_sessao("Sessão removida: não será mais mantida.")
        else:
            self._write_log("A sessão do Telegram existirá apenas durante cada download.")
        self._refresh_data_status()

    # ------------------------------------------------------------ sessão e dados
    def _api(self):
        api_id, api_hash = self.api_id.get().strip(), self.api_hash.get().strip()
        return (int(api_id), api_hash) if api_id.isdecimal() and api_hash else None

    def _clear_session(self):
        if self.ocupado:
            return
        if not self.dados.sessoes_existentes():
            self.dados.remover_sessao()      # apaga eventuais sobras (-journal etc.)
            self._refresh_data_status()
            messagebox.showinfo("Sessão", "Não há sessão local para limpar.")
            return
        if not messagebox.askyesno(
                "Limpar sessão",
                "Isso desconecta a conta salva neste computador.\n"
                "As credenciais e configurações serão mantidas. Continuar?"):
            return
        self._remover_sessao("Sessão removida. As credenciais foram mantidas.")

    def _delete_all(self):
        if self.ocupado:
            return
        if not messagebox.askyesno(
                "Apagar todos os dados",
                "Apagar definitivamente deste computador:\n\n"
                "• API ID, API HASH e telefone\n• a sessão do Telegram\n\n"
                "Pasta de destino, opções de download e arquivos já baixados serão mantidos.\n\n"
                "Deseja apagar?", icon="warning", default="no"):
            return
        api = self._api()                    # necessário para encerrar no servidor
        try:
            self.dados.apagar_credenciais()
        except OSError as exc:
            messagebox.showerror("Erro", f"Não foi possível apagar as credenciais: {exc}")
            return
        for variavel in self.credential_vars.values():
            variavel.set("")
        self.saved = self.dados.carregar()
        self._editing_credentials.clear()
        self._refresh_credential_rows()
        self._remover_sessao("Credenciais e sessão apagadas.", api)

    def _remover_sessao(self, mensagem: str, api=None):
        """Encerra no servidor (quando possível) e apaga os arquivos, sem travar a janela."""
        api = api or self._api()
        existentes = self.dados.sessoes_existentes()
        self._set_busy(True)
        self.status.configure(text="Removendo sessão…", fg=AZUL)

        def trabalho():
            try:
                confirmado = bool(existentes) and api is not None
                for base in existentes:
                    if api is not None:
                        ok = asyncio.run(revogar_sessao(str(base), *api))
                        confirmado = confirmado and ok
                self.dados.remover_sessao()
                aviso = ""
                if existentes and not confirmado:
                    aviso = (" O Telegram não confirmou o encerramento: confira em "
                             "Configurações > Dispositivos no aplicativo.")
                self.eventos.put(("session_removed", mensagem + aviso))
            except Exception as exc:
                self.eventos.put(("session_error", str(exc)))

        self.thread = threading.Thread(target=trabalho, daemon=True)
        self.thread.start()

    # ------------------------------------------------------------ configurações
    def _settings_from_fields(self) -> dict:
        try:
            paralelo = int(self.parallel.get())
        except ValueError:
            paralelo = 8
        return {
            "api_id": self.api_id.get().strip(),
            "api_hash": self.api_hash.get().strip(),
            "telefone": self.phone.get().strip(),
            "canal": self.channel.get().strip(),
            "saida": self.output.get().strip(),
            "hashtags": " ".join(self.tags.get().replace(",", " ").split()),
            "paralelo": paralelo,
            "max_mb": self.max_mb.get().strip(),
            "sem_midia": self.no_media.get(),
            "sem_numeracao": self.no_number.get(),
            "salvar_credenciais": self.save_credentials.get(),
            "manter_sessao": self.keep_session.get(),
        }

    def _persistir(self):
        self.dados.salvar(self._settings_from_fields())
        self.saved = self.dados.carregar()

    def _save_current_settings(self, quiet: bool = False):
        try:
            self._persistir()
        except (OSError, ValueError) as exc:
            if not quiet:
                messagebox.showerror("Erro ao salvar", f"Não foi possível salvar as configurações: {exc}")
            return
        self._editing_credentials.clear()
        self._refresh_credential_rows()
        self._refresh_data_status()
        if not quiet:
            self.status.configure(text="Configurações salvas", fg=VERDE)
            self._write_log("Configurações salvas para a próxima execução.")

    def _choose_folder(self):
        folder = filedialog.askdirectory(initialdir=self.output.get() or str(Path.home()))
        if folder:
            self.output.set(folder)

    def _write_log(self, message: str):
        self.log.configure(state="normal")
        self.log.insert("end", message.rstrip() + "\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    # ------------------------------------------------------------ download
    def _set_busy(self, ocupado: bool, baixando: bool = False):
        self.ocupado = ocupado
        estado = "disabled" if ocupado else "normal"
        for widget in (self.start_btn, self.clear_btn, self.delete_btn,
                       self.chk_credentials, self.chk_session):
            widget.configure(state=estado)
        self.stop_btn.configure(state="normal" if baixando else "disabled")

    def _montar_config(self) -> Config | None:
        channel, api_id = self.channel.get().strip(), self.api_id.get().strip()
        api_hash = self.api_hash.get().strip()
        if not channel or not api_id or not api_hash:
            messagebox.showerror("Dados obrigatórios", "Informe o canal, API ID e API HASH.")
            return None
        if not api_id.isdecimal():
            messagebox.showerror("API ID inválido", "O API ID deve conter apenas números.")
            return None
        try:
            texto_mb = self.max_mb.get().strip().replace(",", ".")
            max_mb = float(texto_mb) if texto_mb else None
            parallel = min(8, max(1, int(self.parallel.get())))
            if max_mb is not None and not 0 < max_mb < float("inf"):
                raise ValueError
        except ValueError:
            messagebox.showerror("Configuração inválida",
                                 "Confira o limite em MB e a quantidade de downloads simultâneos.")
            return None
        saida = self.output.get().strip() or str(Diretorios.downloads() / "SiloTG-Download")
        return Config(
            api_id=int(api_id), api_hash=api_hash, telefone=self.phone.get().strip() or None,
            canal=channel, saida=Path(saida).expanduser(), sessao=str(self.dados.sessao),
            hashtags={t.lstrip("#").lower() for t in self.tags.get().replace(",", " ").split()},
            baixar_midias=not self.no_media.get(),
            max_bytes=int(max_mb * 1024 * 1024) if max_mb else None, tentativas=3,
            numerar=not self.no_number.get(), paralelo=parallel,
            manter_sessao=self.keep_session.get())

    def _start(self):
        if self.ocupado:
            return
        cfg = self._montar_config()
        if cfg is None:
            return
        self._save_current_settings(quiet=True)
        self._set_busy(True, baixando=True)
        self.status.configure(text="Executando…", fg=AZUL)
        self._write_log(f"Iniciando backup de {cfg.canal}…")
        self.execucao = Execucao()
        self.thread = threading.Thread(target=self._run_backup, args=(cfg, self.execucao), daemon=True)
        self.thread.start()

    def _stop(self):
        if self.execucao is None:
            return
        self.stop_btn.configure(state="disabled")
        self.status.configure(text="Parando com segurança…", fg=AMARELO)
        self._write_log("Parando o download; os arquivos .part serão preservados.")
        self.execucao.cancelar()

    async def _solicitar_entrada(self, tipo: str, mensagem: str, inicial: str) -> str | None:
        """Abre o diálogo na thread gráfica sem bloquear o loop do Telegram."""
        loop = asyncio.get_running_loop()
        futuro = loop.create_future()

        def responder(valor):
            def entregar():
                if not futuro.done():
                    futuro.set_result(valor)
            with contextlib.suppress(RuntimeError):     # loop já encerrado
                loop.call_soon_threadsafe(entregar)

        self.eventos.put(("prompt", (tipo, mensagem, inicial, responder)))
        return await futuro

    def _perguntar(self, tipo: str, mensagem: str, inicial: str, responder):
        titulo, mascara = DIALOGOS[tipo]
        valor = None
        try:
            if tipo == "telefone":      # o Telegram não reconheceu a sessão
                self.dados.salvar({"sessao_autenticada": False})
                self._refresh_data_status()
            opcoes = {"parent": self.root, "initialvalue": inicial}
            if mascara:
                opcoes["show"] = mascara
            valor = simpledialog.askstring(titulo, mensagem, **opcoes)
            if tipo == "telefone" and valor and valor.strip():
                self.phone.set(valor.strip())
                self._save_current_settings(quiet=True)
        finally:
            responder(valor)

    def _run_backup(self, cfg: Config, execucao: Execucao):
        writer = _QueueWriter(self.eventos)

        async def backup():
            await BackupCanal(
                cfg,
                painel=ProgressoGUI(self.eventos),
                solicitar_entrada=self._solicitar_entrada,
                ao_autenticar=lambda: self.eventos.put(("authenticated", cfg.manter_sessao)),
            ).executar()

        try:
            with contextlib.redirect_stdout(writer), contextlib.redirect_stderr(writer):
                concluido = execucao.executar(backup)
            writer.flush()
            if concluido:
                self.eventos.put(("done", "Backup concluído."))
            else:
                self.eventos.put(("cancelled", "Download interrompido. Inicie o mesmo "
                                  "backup para continuar de onde parou."))
        except Exception as exc:
            writer.flush()
            if execucao.cancelada:      # erro secundário durante o encerramento
                self.eventos.put(("cancelled", f"Download interrompido ({exc})."))
            else:
                self.eventos.put(("error", f"Falha: {exc}"))

    # ------------------------------------------------------------ eventos
    def _finalizar(self, texto: str, cor: str, mensagem: str):
        self.execucao = None
        self._set_busy(False)
        self.status.configure(text=texto, fg=cor)
        self._write_log(mensagem)
        self._refresh_data_status()

    def _tratar_evento(self, kind, message):
        if kind == "log":
            self._write_log(message)
        elif kind == "prompt":
            self._perguntar(*message)
        elif kind == "authenticated":
            self.dados.salvar({"sessao_autenticada": message})
            self._refresh_data_status()
        elif kind == "done":
            self._finalizar("Concluído", VERDE, message)
        elif kind == "cancelled":
            self._finalizar("Interrompido", AMARELO, message)
        elif kind == "session_removed":
            self._finalizar("Pronto", VERDE, message)
        elif kind == "session_error":
            self._finalizar("Erro", VERMELHO, message)
            messagebox.showerror("Erro ao remover sessão", message)
        elif kind == "error":
            self._finalizar("Erro", VERMELHO, message)
            if not self.fechando:
                messagebox.showerror("Erro no backup", message)

    def _processar_eventos(self):
        while True:
            try:
                kind, message = self.eventos.get_nowait()
            except queue.Empty:
                return
            try:
                self._tratar_evento(kind, message)
            except Exception as exc:      # um evento com erro não para a interface
                self._write_log(f"Erro na interface: {exc}")

    def _poll_events(self):
        self._processar_eventos()
        self._poll_id = self.root.after(120, self._poll_events)

    def _on_close(self):
        if self.fechando:
            return
        if self.ocupado:
            if not messagebox.askyesno("Sair", "Há uma operação em andamento. Parar e sair?"):
                return
            self.fechando = True
            self._stop()
            self._aguardar_e_fechar()
            return
        self.fechando = True
        self._destruir()

    def _aguardar_e_fechar(self, restantes: int = 300):
        """Espera os workers encerrarem (até ~30 s) antes de destruir a janela."""
        if self.thread is not None and self.thread.is_alive() and restantes > 0:
            self.root.after(100, self._aguardar_e_fechar, restantes - 1)
            return
        self._processar_eventos()
        self._destruir()

    def _destruir(self):
        self._save_current_settings(quiet=True)
        self.root.after_cancel(self._poll_id)
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def iniciar_gui():
    try:
        janela = SiloTGWindow()
    except tk.TclError as exc:
        raise SystemExit(f"ERRO: não foi possível abrir a interface gráfica ({exc}). "
                         "Rode a partir de uma sessão com ambiente gráfico.")
    janela.run()
