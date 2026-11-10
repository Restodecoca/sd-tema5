"""Protocolo de aplicacao: mensagens JSON delimitadas por nova linha.

Cada mensagem ocupa exatamente uma linha UTF-8.  O formato e simples de
depurar (``nc``/``telnet``) e permite varias mensagens por conexao TCP,
caracteristica usada pelo pool de conexoes do agregador.
"""

from __future__ import annotations

import json
import socket
import time
from collections.abc import Mapping
from typing import Self, cast

TAMANHO_MAXIMO_MENSAGEM = 1_048_576  # 1 MiB
TAMANHO_MAXIMO_TEXTO = 200
MAXIMO_DE_ITENS = 10


class ErroProtocolo(Exception):
    """Falha de enquadramento ou de decodificacao de uma mensagem."""


class ConexaoEncerrada(ErroProtocolo):
    """O peer fechou a conexao TCP."""


class ErroRequisicao(ErroProtocolo):
    """Mensagem valida em JSON, mas com campos obrigatorios invalidos."""


def codificar(mensagem: Mapping[str, object]) -> bytes:
    """Serializa uma mensagem como uma linha JSON compacta."""
    try:
        texto = json.dumps(
            dict(mensagem),
            ensure_ascii=False,
            separators=(",", ":"),
            allow_nan=False,
        )
    except (TypeError, ValueError) as exc:  # pragma: no cover - erro de programacao
        raise ErroProtocolo(f"mensagem nao serializavel: {exc}") from exc
    return texto.encode("utf-8") + b"\n"


def decodificar(linha: bytes) -> dict[str, object]:
    """Decodifica uma linha sem o delimitador ``\\n``."""
    if not linha.strip():
        raise ErroProtocolo("mensagem vazia")
    try:
        dados: object = json.loads(linha.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ErroProtocolo(f"JSON invalido: {exc}") from exc
    if not isinstance(dados, dict):
        raise ErroProtocolo("a mensagem deve ser um objeto JSON")
    return cast("dict[str, object]", dados)


def exigir_texto(
    mensagem: Mapping[str, object],
    campo: str,
    *,
    tamanho_maximo: int = TAMANHO_MAXIMO_TEXTO,
) -> str:
    """Obtem um campo textual obrigatorio, sem espacos nas bordas."""
    valor = mensagem.get(campo)
    if not isinstance(valor, str):
        raise ErroRequisicao(f"campo '{campo}' deve ser um texto")
    texto = valor.strip()
    if not texto:
        raise ErroRequisicao(f"campo '{campo}' nao pode ser vazio")
    if len(texto) > tamanho_maximo:
        raise ErroRequisicao(f"campo '{campo}' excede {tamanho_maximo} caracteres")
    return texto


def exigir_lista_texto(
    mensagem: Mapping[str, object],
    campo: str,
    *,
    maximo_itens: int = MAXIMO_DE_ITENS,
) -> list[str]:
    """Obtem uma lista obrigatoria de textos nao vazios."""
    valor = mensagem.get(campo)
    if not isinstance(valor, list):
        raise ErroRequisicao(f"campo '{campo}' deve ser uma lista de textos")
    itens = cast("list[object]", valor)
    if not itens:
        raise ErroRequisicao(f"campo '{campo}' nao pode ser vazio")
    if len(itens) > maximo_itens:
        raise ErroRequisicao(f"campo '{campo}' aceita no maximo {maximo_itens} itens")
    return [
        exigir_texto({"item": item}, "item", tamanho_maximo=TAMANHO_MAXIMO_TEXTO) for item in itens
    ]


class Conexao:
    """Canal bidirecional de mensagens JSON sobre um socket TCP."""

    def __init__(
        self,
        soquete: socket.socket,
        *,
        timeout_s: float | None = None,
        max_mensagem: int = TAMANHO_MAXIMO_MENSAGEM,
    ) -> None:
        self._soquete = soquete
        self._timeout_s = timeout_s
        self._max_mensagem = max_mensagem
        self._buffer = bytearray()
        if timeout_s is not None:
            self._soquete.settimeout(timeout_s)

    @classmethod
    def conectar(
        cls,
        host: str,
        porta: int,
        *,
        timeout_s: float = 5.0,
        max_mensagem: int = TAMANHO_MAXIMO_MENSAGEM,
    ) -> Self:
        """Abre uma conexao TCP com timeout de leitura/escrita."""
        soquete = socket.create_connection((host, porta), timeout=timeout_s)
        return cls(soquete, timeout_s=timeout_s, max_mensagem=max_mensagem)

    @property
    def fechada(self) -> bool:
        """Indica se o socket subjacente ja foi fechado."""
        return self._soquete.fileno() < 0

    def enviar(self, mensagem: Mapping[str, object]) -> None:
        """Serializa e envia uma mensagem JSON como uma linha."""
        self._soquete.sendall(codificar(mensagem))

    def ajustar_timeout(self, timeout_s: float | None) -> None:
        """Atualiza o timeout, usado ao reciclar conexoes de um pool."""
        self._timeout_s = timeout_s
        self._soquete.settimeout(timeout_s)

    def receber(self, *, deadline: float | None = None) -> dict[str, object]:
        """Le uma mensagem completa, mesmo que chegue fragmentada pela rede.

        ``deadline`` e um instante de ``time.monotonic()`` que limita o tempo
        total da mensagem, inclusive contra envio lento byte a byte.
        """
        while True:
            fim = self._buffer.find(b"\n")
            if fim >= 0:
                if fim > self._max_mensagem:
                    raise ErroProtocolo(f"mensagem excede o limite de {self._max_mensagem} bytes")
                linha = bytes(self._buffer[:fim])
                del self._buffer[: fim + 1]
                return decodificar(linha)
            if len(self._buffer) > self._max_mensagem:
                raise ErroProtocolo(f"mensagem excede o limite de {self._max_mensagem} bytes")
            if deadline is not None:
                restante = deadline - time.monotonic()
                if restante <= 0:
                    raise TimeoutError("prazo da mensagem esgotado")
                self._soquete.settimeout(restante)
            bloco = self._soquete.recv(65_536)
            if not bloco:
                raise ConexaoEncerrada("conexao encerrada pelo peer")
            self._buffer.extend(bloco)

    def fechar(self) -> None:
        """Encerra o socket de forma silenciosa e idempotente."""
        try:
            self._soquete.shutdown(socket.SHUT_RDWR)
        except OSError:
            pass
        self._soquete.close()

    def __enter__(self) -> Self:
        return self

    def __exit__(self, *_: object) -> None:
        self.fechar()
