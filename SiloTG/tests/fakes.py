"""Dublês de teste: cliente/mensagens do Telegram falsos."""

from datetime import datetime
from pathlib import Path


class FakeFile:
    def __init__(self, name, size, mime, id_=1):
        self.name, self.size, self.mime_type, self.id = name, size, mime, id_
        self.ext = Path(name).suffix if name else ".bin"


class FakeClient:
    def __init__(self, msgs=()):
        self.msgs = list(msgs)

    async def iter_messages(self, entidade, reverse=True):
        for m in self.msgs:
            yield m

    async def iter_download(self, media, offset=0, request_size=0,
                            chunk_size=0, file_size=None):
        data = (b"x" * file_size)[offset:]
        for i in range(0, len(data), 1000):
            yield data[i:i + 1000]


class FakeMsg:
    def __init__(self, id_, texto="", file=None, grouped=None, client=None):
        self.id, self.message, self.text = id_, texto, texto
        self.file, self.grouped_id, self.client = file, grouped, client
        self.photo = self.video = self.voice = self.audio = None
        self.media = object() if file else None
        self.date, self.edit_date = datetime(2026, 1, 1), None
        self.sender_id, self.reply_to_msg_id = 7, None
        self.fwd_from, self.views, self.forwards, self.action = None, 3, 0, None
