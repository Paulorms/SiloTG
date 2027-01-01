# Estrutura (POO)

silotg.py            -> ponto de entrada fino (chama SiloTGApp)
silotg_core/
  constantes.py         -> VERSAO, TAMANHO_REQUISICAO, SEM_CATEGORIA, PASTA_INDICES, REGEX_HASHTAG
  config.py             -> Config (dataclass)
  texto.py              -> Texto (limpar_nome, extrair_hashtags)
  armazenamento.py      -> ArmazenamentoJson (escrita atômica)
  sistema.py            -> Diretorios, ArquivoSessao, ConfiguradorLog
  categorias.py         -> MapaCategorias, NomePasta, Classificador
  midia.py              -> Midia (tipo/nome), BaixadorMidia (download retomável)
  arquivador.py         -> ArquivadorMensagens (ja_salva, processar)
  resolvedor.py         -> ResolvedorCanal (@user, link público ou convite privado t.me/+HASH)
  escaneador.py         -> EscaneadorHistorico + ResultadoEscaneamento
  trabalhador.py        -> Trabalhador (consumidor da fila)
  relatorio.py          -> RelatorioBackup
  backup.py             -> BackupCanal (orquestrador)
  autenticacao.py       -> login/logout do Telegram por callbacks (sem terminal)
  execucao.py           -> Execucao (cancelamento entre threads)
  persistencia.py       -> GerenciadorDados (configurações, credenciais, sessão)
  app.py                -> SiloTGApp
  interface/            -> TUDO que toca o terminal (a lógica não importa daqui, exceto via Progresso)
    progresso.py        -> Progresso (ABC), ProgressoSilencioso (para testes)
    painel.py           -> Painel(Progresso): linha de progresso no terminal
    banner.py           -> Banner
    cli.py              -> LinhaDeComando (argparse -> Config)
    gui.py              -> SiloTGWindow (Tkinter)
tests/                  -> testes unitários (sem rede, sem terminal)

Rodar os testes:  python3 -m unittest discover -s . -t .
