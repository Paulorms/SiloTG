"""Constantes globais do SiloTG."""

import re

VERSAO = "2.3.0"

# Telethon aceita requisições de download de até 512 KiB.
TAMANHO_REQUISICAO = 512 * 1024

SEM_CATEGORIA = "Sem_categoria"
PASTA_INDICES = "_indices"
REGEX_HASHTAG = re.compile(r"(?<!\w)#[A-Za-zÀ-ÿ0-9_]+")
