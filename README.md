# SiloTG

Backup e organização local de mensagens e mídias de canais do Telegram.

O SiloTG lê o histórico de um canal ao qual sua conta tem acesso, identifica categorias por hashtags e mensagens de índice, e salva as mensagens em JSON e as mídias em pastas organizadas.

<img width="1920" height="1048" alt="Captura de tela de 2027-01-01 18-48-46" src="https://github.com/user-attachments/assets/6ba0d5b8-878c-4ac8-9d23-5bfb447488a1" />


## Recursos

- Interface gráfica com login pelo Telegram, botão para parar e retomar downloads e gestão de credenciais e sessão.
- Mensagens em JSON individuais e mídias (fotos, vídeos, áudios, voz, documentos).
- Categorias identificadas pelos índices e hashtags do próprio canal, com filtro opcional por hashtag.
- Canais públicos (`@usuario`, `t.me/usuario`) e privados (`t.me/+CODIGO`, desde que sua conta já participe).
- Downloads simultâneos configuráveis (padrão: 8; máximo: 8) com painel de progresso, velocidade e tempo restante.
- Retomada de backups interrompidos (arquivos `.part`) e verificação do tamanho final.
- Tentativas automáticas em falhas e espera em limites `FloodWait`.
- Logs e relatório JSON por execução.
- Sessão local com permissão restrita (Linux/macOS).

## Requisitos

- Python 3.10 ou superior com Tkinter.
- Linux ou Windows.
- Conta do Telegram com acesso ao canal.
- `API ID` e `API hash` de [my.telegram.org](https://my.telegram.org) → **API development tools**.

No Windows, instale o Python pelo [python.org](https://www.python.org/downloads/) marcando **tcl/tk and IDLE** e **Add python.exe to PATH**. No Debian/Ubuntu: `sudo apt install python3-tk python3-venv`.

## Como iniciar

| Sistema | Abrir o programa | Criar atalho com ícone |
|---|---|---|
| Windows | dois cliques em `iniciar.bat` | dois cliques em `instalar-atalho.bat` |
| Linux | `bash iniciar.sh` | `bash instalar-atalho.sh` |

Os scripts criam a `.venv`, instalam as dependências (`requirements.txt`) quando necessário e abrem a interface. A primeira execução precisa de internet. O atalho aponta para a pasta atual; se movê-la, instale o atalho novamente.

## Interface gráfica

1. Informe o API ID, o API HASH, o telefone (formato internacional, ex.: `+5511999999999`) e o canal.
2. Escolha a pasta de destino e as opções de download.
3. Clique em **Iniciar backup**. O telefone, o código de login e a senha de duas etapas são pedidos em diálogos.

| Opção ou botão | Efeito |
|---|---|
| Salvar credenciais | Guarda API ID, API HASH e telefone em `~/.config/silotg/config.json`. Desmarcar apaga na hora. |
| Manter sessão do Telegram | Guarda o login em `~/.local/share/silotg/`. Desmarcar encerra e apaga a sessão; o login vale só durante cada download. |
| Limpar sessão | Encerra e apaga a sessão (inclusive `silotg.session` da pasta do projeto, usada pelo terminal). Mantém as credenciais. |
| Apagar todos os dados | Apaga credenciais e sessão, após confirmação. Mantém configurações gerais e arquivos baixados. |
| Parar download | Cancela com segurança e preserva os `.part`. Inicie o mesmo backup para retomar. |

### Dados e segurança

| Dado | Local (dentro da pasta do usuário) |
|---|---|
| Configurações e credenciais | `.config/silotg/config.json` |
| Sessão do Telegram | `.local/share/silotg/silotg.session` |

Esses arquivos **não são criptografados**. No Linux recebem permissão `0600`; no Windows a proteção depende das permissões da sua pasta de usuário. Quem copiar o `.session` pode acessar sua conta: não o compartilhe nem o versione. Em caso de suspeita, encerre a sessão no Telegram em **Configurações > Dispositivos**. A senha 2FA e o código de login nunca são gravados.

## Uso pelo terminal (opcional)

Informando argumentos, o programa roda sem interface gráfica e pede o login no próprio terminal. Ative a `.venv` antes (`source .venv/bin/activate` no Linux, `.venv\Scripts\activate` no Windows):

```bash
python silotg.py @canal
python silotg.py "https://t.me/+CODIGO"   # canal privado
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

### Canais privados

Links `t.me/+CODIGO` só funcionam se a conta usada no SiloTG **já participa** do canal. Entre pelo app do Telegram, com a mesma conta, e tente novamente. O SiloTG não entra em canais automaticamente.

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

Inicie o mesmo canal com a mesma pasta de destino. Itens concluídos são ignorados e downloads interrompidos continuam do `.part` (não o apague).

## Desenvolvimento

A organização do código está em [ESTRUTURA.md](ESTRUTURA.md). Testes (sem rede; os da interface são ignorados se não houver tela):

```bash
python -m unittest discover -s . -t .
```

## Solução de problemas

- **`No module named 'telethon'`** ou **`externally-managed-environment`**: use o `iniciar.bat` ou o `iniciar.sh`, que instalam as dependências.
- **Downloads lentos**: confira, nesta ordem:
  1. **`cryptg`**: sem ele a descriptografia é muito lenta. Se aparecer o `AVISO` ao iniciar, ou `pip show cryptg` não retornar nada, rode `pip install cryptg` com o `.venv` ativo.
  2. **Limite do Telegram**: o servidor pode limitar a velocidade de arquivos grandes, principalmente em contas sem Premium. Não há como contornar pelo programa.
  3. **Rede**: VPN, Wi-Fi fraco ou limitação do provedor. Teste sem VPN e, se possível, com cabo.
  4. **Downloads simultâneos demais** (`--paralelo`): mais downloads simultâneos nem sempre aumentam a velocidade total e podem provocar esperas (`FloodWait`). Compare com `--paralelo 3` ou `4`.
- **`Cannot find any entity` / erro de convite**: veja *Canais privados*.
- **Execução interrompida**: rode o mesmo comando para continuar.

## Uso responsável

Use somente em canais e conteúdos que você tem autorização para arquivar. Respeite direitos autorais, privacidade, a legislação aplicável e os termos do Telegram.

## Licença

MIT. Consulte o arquivo `LICENSE`.
