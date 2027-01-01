# SiloTG

Backup e organização local de mensagens e mídias de canais do Telegram.

O SiloTG lê o histórico de um canal ao qual sua conta tem acesso, identifica categorias por hashtags e mensagens de índice, e salva as mensagens em JSON e as mídias em pastas organizadas.

## Recursos

- Mensagens em JSON individuais e mídias (fotos, vídeos, áudios, voz, documentos).
- Categorias identificadas pelos índices e hashtags do próprio canal, com filtro opcional por hashtag.
- Canais públicos (`@usuario`, `t.me/usuario`) e privados (`t.me/+CODIGO`, desde que sua conta já participe).
- Downloads simultâneos configuráveis (padrão: 8; máximo: 8) com painel de progresso, velocidade e tempo restante.
- Retomada de backups interrompidos (arquivos `.part`) e verificação do tamanho final.
- Tentativas automáticas em falhas e espera em limites `FloodWait`.
- Logs e relatório JSON por execução.
- Sessão local com permissão restrita (Linux/macOS).

## Requisitos

- Python 3.10 ou superior (Linux, macOS ou Windows).
- Conta do Telegram com acesso ao canal.
- `API ID` e `API hash` de [my.telegram.org](https://my.telegram.org) → **API development tools**.

`cryptg` acelera muito os downloads e vem no `requirements.txt`. O `api_hash` e o arquivo `.session` dão acesso à sua conta: não os compartilhe nem os versione.

## Instalação

```bash
python3 -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
python -m pip install -r requirements.txt
```

Ative o `.venv` sempre que abrir um novo terminal. No Debian/Ubuntu, se faltar o `venv`: `sudo apt install python3-venv`. Não use `sudo pip`.

## Uso

```bash
python silotg.py                       # modo interativo
python silotg.py @canal                # canal público
python silotg.py "https://t.me/+CODIGO"  # canal privado (aspas por causa do +)
```

| Opção | Descrição |
|---|---|
| `canal` | Link ou `@username`. Se omitido, será solicitado. |
| `-o`, `--saida` | Pasta-base de saída (padrão: `Downloads/SiloTG-Download`). |
| `-t`, `--hashtag` | Baixa só estas hashtags, sem `#` (ex.: `--hashtag F1 F2`). |
| `--sem-midia` | Salva só as mensagens. |
| `--max-mb N` | Ignora arquivos maiores que N MB. |
| `--tentativas N` | Tentativas por arquivo (padrão: 3). |
| `--paralelo N` | Downloads simultâneos, de 1 a 8 (padrão: 8). |
| `--sem-numeracao` | Pastas sem prefixo numérico (`introducao` em vez de `01_introducao`). |
| `--sessao NOME` | Nome do arquivo de sessão (padrão: `silotg`). |
| `--api-id`, `--api-hash`, `--telefone` | Credenciais; também aceitam `TELEGRAM_API_ID`, `TELEGRAM_API_HASH`, `TELEGRAM_PHONE`. |
| `--version` | Exibe a versão. |

Na primeira execução o Telegram pode pedir telefone, código de login e senha de duas etapas.

- **Telefone:** informe o número completo, com código do país e DDD, no formato internacional (ex.: `+5511999999999` para o Brasil).
- **API hash:** ao digitar no terminal, o texto fica oculto (nada aparece enquanto você digita ou cola). É normal; basta colar e pressionar Enter.

### Canais privados

Links `t.me/+CODIGO` só funcionam se a conta usada no SiloTG **já participa** do canal. Entre pelo app do Telegram, com a mesma conta, e rode o comando de novo. O SiloTG não entra em canais automaticamente.

## Estrutura de saída

```text
SiloTG-Download/
└── Nome do canal/
    ├── indice_geral.json
    ├── indices_originais.json
    ├── logs/                      # backup.log e relatorio_AAAAMMDD_HHMMSS.json
    ├── <categoria>/               # ex.: 01_introducao (nome vem do índice do canal)
    │   ├── mensagens/ID.json
    │   └── midias/{fotos,videos,audios,documentos}/
    ├── _indices/
    └── Sem_categoria/
```

As pastas de categoria **não são fixas**: o nome vem das mensagens de índice do canal ("1. Introdução" vira `01_introducao`). Se a hashtag não está em nenhum índice, a pasta usa o nome da própria hashtag. Mensagens com várias hashtags (os próprios índices) vão para `_indices`; as sem hashtag, para `Sem_categoria`.

## Retomar um backup

Rode o mesmo comando, com a mesma pasta de saída e a mesma sessão. Mensagens e mídias concluídas são ignoradas, e downloads interrompidos continuam do `.part` (não o apague). Mudar filtros ou opções entre execuções altera o que será processado.

## Estrutura do código

```text
silotg.py              # ponto de entrada
silotg_core/           # lógica, uma classe por responsabilidade
├── backup.py             # BackupCanal (orquestrador)
├── resolvedor.py         # ResolvedorCanal (@user, link, convite)
├── escaneador.py         # EscaneadorHistorico
├── categorias.py         # MapaCategorias, NomePasta, Classificador
├── midia.py              # Midia, BaixadorMidia
├── arquivador.py         # ArquivadorMensagens
├── trabalhador.py        # Trabalhador (fila paralela)
├── relatorio.py          # RelatorioBackup
└── interface/            # terminal: Painel, Banner, LinhaDeComando
tests/                    # testes unitários (sem rede)
```

Testes: `python -m unittest discover -s . -t .`

## Solução de problemas

- **`No module named 'telethon'`** ou **`externally-managed-environment`**: ative o `.venv` e rode `pip install -r requirements.txt`.
- **Downloads lentos**: confira, nesta ordem:
  1. **`cryptg`**: sem ele a descriptografia é muito lenta. Se aparecer o `AVISO` ao iniciar, ou `pip show cryptg` não retornar nada, rode `pip install cryptg` com o `.venv` ativo.
  2. **Limite do Telegram**: o servidor pode limitar a velocidade de arquivos grandes, principalmente em contas sem Premium. Não há como contornar pelo programa.
  3. **Rede**: VPN, Wi-Fi fraco ou limitação do provedor. Teste sem VPN e, se possível, com cabo.
  4. **`--paralelo` alto demais**: mais downloads simultâneos nem sempre aumentam a velocidade total e podem provocar esperas (`FloodWait`). Compare com `--paralelo 3` ou `4`.
- **`Cannot find any entity` / erro de convite**: veja *Canais privados*.
- **Execução interrompida**: rode o mesmo comando para continuar.

## Uso responsável

Use somente em canais e conteúdos que você tem autorização para arquivar. Respeite direitos autorais, privacidade, a legislação aplicável e os termos do Telegram.

## Licença

MIT. Consulte o arquivo `LICENSE`.

## Interface gráfica

Um único script cria a `.venv`, instala ou atualiza as dependências, confere o Tkinter e abre a janela:

```bash
bash iniciar.sh      # Linux, macOS ou Windows (Git Bash)
```

No Windows, também é possível dar dois cliques em `iniciar.bat` (não precisa do Git Bash).

### Atalho com ícone

- **Windows:** dê dois cliques em `instalar-atalho.bat`.
- **Linux:** rode `bash instalar-atalho.sh`.

O atalho aponta para a pasta atual. Se movê-la, instale o atalho novamente.

A janela abre maximizada. Telefone, código de login e senha de duas etapas são pedidos em diálogos, nunca no terminal.

| Opção ou botão | Efeito |
|---|---|
| Salvar credenciais | Guarda API ID, API HASH e telefone em `~/.config/silotg/config.json`. Desmarcar apaga na hora. |
| Manter sessão do Telegram | Guarda o login em `~/.local/share/silotg/`. Desmarcar encerra e apaga a sessão; o login vale só durante cada download. |
| Limpar sessão | Encerra e apaga a sessão (inclusive `silotg.session` da pasta do projeto, usada pelo terminal). Mantém as credenciais. |
| Apagar todos os dados | Apaga credenciais e sessão, após confirmação. Mantém configurações gerais e arquivos baixados. |
| Parar download | Cancela com segurança e preserva os `.part`. Inicie o mesmo backup para retomar. |

O `api_hash` é salvo sem criptografia (no Linux/macOS, com permissão `0600`). A senha 2FA e o código de login nunca são gravados.

Para usar o terminal, informe argumentos (ex.: `python silotg.py @canal`). Esse modo continua pedindo o login no próprio terminal.
