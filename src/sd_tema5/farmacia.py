"""Servico TCP de uma farmacia independente.

Cada farmacia roda como um processo separado (CLI ``sd-tema5 farmacia``),
escuta em uma porta TCP propria e consulta seu banco SQLite.  O servidor e
multithread: uma thread atende cada conexao, permitindo varios clientes e o
agregador simultaneamente.
"""

from __future__ import annotations

import logging
import random
import socket
import socketserver
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Annotated, cast

from pydantic import BaseModel, ConfigDict, Field

from sd_tema5.banco import BancoFarmacia, Produto
from sd_tema5.mensagens import (
    BuscaFarmacia,
    ErroRequisicao,
    InfoFarmacia,
    ItemPreco,
    RequisicaoFarmaciaBase,
    RespostaBusca,
    RespostaErro,
    RespostaInfo,
    RespostaPing,
    validar_requisicao_farmacia,
)
from sd_tema5.protocolo import Conexao, ConexaoEncerrada, ErroProtocolo

logger = logging.getLogger(__name__)

RespostaFarmacia = RespostaBusca | RespostaPing | RespostaInfo


class ConfiguracaoFarmacia(BaseModel):
    """Parametros de inicializacao de um servico de farmacia."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    nome: str | None = None
    caminho_banco: Path
    host: str = "127.0.0.1"
    porta: Annotated[int, Field(ge=0, le=65535)] = 9100
    latencia_ms: Annotated[float, Field(ge=0.0, le=60_000.0)] = 0.0
    jitter_ms: Annotated[float, Field(ge=0.0, le=60_000.0)] = 0.0
    """Variacao aleatoria uniforme (+/-) aplicada a latencia de cada busca."""


class ServicoFarmacia:
    """Ciclo de vida e regras de negocio de uma farmacia."""

    def __init__(self, configuracao: ConfiguracaoFarmacia) -> None:
        self._configuracao = configuracao
        self._banco = BancoFarmacia(configuracao.caminho_banco)
        self._nome = configuracao.nome or self._banco.nome_farmacia()
        # A conexao usada para ler o nome pertence a thread principal e nao
        # deve ficar retida; handlers terao suas proprias conexoes.
        self._banco.fechar_conexao_da_thread()
        self._latencia_ms = configuracao.latencia_ms
        self._servidor: ServidorFarmacia | None = None
        self._thread: threading.Thread | None = None
        self._iniciado_em: float | None = None

    @property
    def nome(self) -> str:
        """Nome exibido da farmacia nas respostas."""
        return self._nome

    @property
    def caminho_banco(self) -> Path:
        """Caminho do banco SQLite usado por esta farmacia."""
        return self._configuracao.caminho_banco

    @property
    def latencia_ms(self) -> float:
        """Latencia artificial aplicada antes de cada consulta ao banco."""
        return self._latencia_ms

    @latencia_ms.setter
    def latencia_ms(self, valor: float) -> None:
        """Ajusta a latencia artificial (usado nos experimentos)."""
        if valor < 0:
            raise ValueError("latencia nao pode ser negativa")
        self._latencia_ms = valor

    @property
    def endereco(self) -> tuple[str, int]:
        """Endereco (host, porta) efetivamente ligado pelo servidor."""
        if self._servidor is None:
            raise RuntimeError("servico nao esta em execucao")
        host, porta = cast("tuple[str, int]", self._servidor.server_address)
        return host, porta

    @property
    def uptime_s(self) -> float:
        """Tempo, em segundos, desde que o servico foi iniciado."""
        if self._iniciado_em is None:
            return 0.0
        return max(0.0, time.monotonic() - self._iniciado_em)

    def iniciar(self) -> None:
        """Liga o servidor TCP e inicia a thread de accept."""
        if self._servidor is not None:
            raise RuntimeError("servico ja esta em execucao")
        self._servidor = ServidorFarmacia((self._configuracao.host, self._configuracao.porta), self)
        self._iniciado_em = time.monotonic()
        self._thread = threading.Thread(
            target=self._servidor.serve_forever,
            kwargs={"poll_interval": 0.1},
            name=f"farmacia-{self._nome}",
            daemon=True,
        )
        self._thread.start()
        logger.info("farmacia %s escutando em %s", self._nome, self.endereco)

    def parar(self) -> None:
        """Encerra o servidor, fecha conexoes keep-alive e o banco."""
        servidor, thread = self._servidor, self._thread
        self._servidor = None
        self._thread = None
        self._iniciado_em = None
        if servidor is not None:
            servidor.shutdown()
            servidor.server_close()
            servidor.encerrar_conexoes()
        if thread is not None:
            thread.join(timeout=5.0)
        self._banco.fechar()
        logger.info("farmacia %s encerrada", self._nome)

    def fechar_conexao_da_thread(self) -> None:
        """Fecha a conexao SQLite da thread do handler atual."""
        self._banco.fechar_conexao_da_thread()

    def _espera_ms(self) -> float:
        """Latencia artificial desta busca: base mais jitter uniforme, nunca negativa."""
        jitter = self._configuracao.jitter_ms
        variacao = random.uniform(-jitter, jitter) if jitter > 0 else 0.0
        return max(0.0, self._latencia_ms + variacao)

    def processar(self, requisicao: RequisicaoFarmaciaBase) -> RespostaFarmacia:
        """Executa uma requisicao validada e mede o tempo de processamento."""
        inicio = time.perf_counter()
        if isinstance(requisicao, BuscaFarmacia):
            espera_ms = self._espera_ms()
            if espera_ms > 0:
                time.sleep(espera_ms / 1000.0)
            produtos = self._banco.buscar(
                requisicao.produto,
                limite=requisicao.limite,
                ordenar=requisicao.ordenar,
                categoria=requisicao.categoria,
                somente_estoque=requisicao.somente_estoque,
            )
            tempo_ms = (time.perf_counter() - inicio) * 1000.0
            return RespostaBusca(
                fonte=self._nome,
                produto=requisicao.produto,
                resultados=[_item_preco(produto) for produto in produtos],
                tempo_ms=max(0.0, tempo_ms),
            )
        if isinstance(requisicao, InfoFarmacia):
            return RespostaInfo(
                fonte=self._nome,
                produtos=self._banco.contar(),
                latencia_ms=self._latencia_ms,
                uptime_s=self.uptime_s,
            )
        return RespostaPing(
            fonte=self._nome,
            horario=datetime.now(UTC).isoformat(timespec="seconds"),
        )


def _item_preco(produto: Produto) -> ItemPreco:
    return ItemPreco(
        nome=produto.nome,
        categoria=produto.categoria,
        preco_centavos=produto.preco_centavos,
        estoque=produto.estoque,
    )


class ServidorFarmacia(socketserver.ThreadingTCPServer):
    """Servidor TCP multithread de uma farmacia."""

    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 128

    def __init__(self, endereco: tuple[str, int], servico: ServicoFarmacia) -> None:
        self.servico = servico
        self._ativos: set[socket.socket] = set()
        self._ativos_lock = threading.Lock()
        super().__init__(endereco, HandlerFarmacia)

    def registrar_conexao(self, soquete: socket.socket) -> None:
        """Registra uma conexao ativa para poder fecha-la no shutdown."""
        with self._ativos_lock:
            self._ativos.add(soquete)

    def desregistrar_conexao(self, soquete: socket.socket) -> None:
        """Remove uma conexao que terminou normalmente."""
        with self._ativos_lock:
            self._ativos.discard(soquete)

    def encerrar_conexoes(self, timeout_s: float = 5.0) -> None:
        """Fecha conexoes keep-alive e espera os handlers terminarem."""
        with self._ativos_lock:
            ativos = list(self._ativos)
        for soquete in ativos:
            try:
                soquete.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
        prazo = time.monotonic() + timeout_s
        while time.monotonic() < prazo:
            with self._ativos_lock:
                if not self._ativos:
                    return
            time.sleep(0.02)


class HandlerFarmacia(socketserver.BaseRequestHandler):
    """Atende uma conexao de cliente da farmacia."""

    def handle(self) -> None:
        """Registra a conexao e delega o atendimento, removendo-a ao final."""
        servidor = cast("ServidorFarmacia", self.server)
        soquete = cast("socket.socket", self.request)
        servidor.registrar_conexao(soquete)
        try:
            self._atender(servidor, soquete)
        finally:
            servidor.desregistrar_conexao(soquete)
            servidor.servico.fechar_conexao_da_thread()

    def _atender(self, servidor: ServidorFarmacia, soquete: socket.socket) -> None:
        try:
            conexao = Conexao(soquete, timeout_s=60.0)
        except OSError:
            return
        while True:
            try:
                mensagem = conexao.receber()
            except ConexaoEncerrada:
                return
            except ErroProtocolo as exc:
                self._enviar(conexao, RespostaErro(codigo="protocolo", erro=str(exc)))
                return
            except (TimeoutError, OSError):
                return
            try:
                requisicao = validar_requisicao_farmacia(mensagem)
            except ErroRequisicao as exc:
                if not self._enviar(
                    conexao,
                    RespostaErro(codigo="requisicao_invalida", erro=str(exc)),
                ):
                    return
                continue
            try:
                resposta = servidor.servico.processar(requisicao)
            except Exception:
                logger.exception(
                    "erro ao processar requisicao na farmacia %s", servidor.servico.nome
                )
                if not self._enviar(
                    conexao,
                    RespostaErro(codigo="interno", erro="erro interno do servico"),
                ):
                    return
                continue
            if not self._enviar(conexao, resposta):
                return

    @staticmethod
    def _enviar(conexao: Conexao, resposta: BaseModel) -> bool:
        try:
            conexao.enviar(resposta.model_dump(mode="json"))
        except OSError:
            return False
        return True
