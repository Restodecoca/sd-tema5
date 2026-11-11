"""Agregador concorrente de consultas as farmacias.

O agregador e um servidor TCP multithread.  Para cada consulta ele dispara
uma tarefa por farmacia em um ``ThreadPoolExecutor`` compartilhado e
consolida os resultados.  Conexoes TCP com as farmacias sao mantidas em um
pool por fonte, evitando o custo de handshake a cada pesquisa.
"""

from __future__ import annotations

import logging
import queue
import socket
import socketserver
import threading
import time
from collections.abc import Callable, Generator, Sequence
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Annotated, Literal, Self, cast

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationError,
    model_validator,
)

from sd_tema5.mensagens import (
    Comparar,
    Consultar,
    Criterio,
    ErroRequisicao,
    Falha,
    ItemFonte,
    MelhorItem,
    Modo,
    RankingFonte,
    RequisicaoAgregadorBase,
    RespostaBusca,
    RespostaConsulta,
    RespostaErro,
    RespostaPingAgregador,
    RespostaStats,
    ResultadoConsolidado,
    ResultadoFonte,
    Stats,
    Tempos,
    TipoFalha,
    validar_requisicao_agregador,
)
from sd_tema5.protocolo import Conexao, ConexaoEncerrada, ErroProtocolo

logger = logging.getLogger(__name__)

LIMITE_RESULTADOS = 500
MAXIMO_TENTATIVAS_POOL = 2
# Folga entre o timeout pedido e o prazo global da consulta concorrente: o prazo
# de cada fonte vence primeiro (e traz a causa real); o global so protege contra
# bloqueios fora dela, como a espera por uma conexao livre do pool.
FOLGA_PRAZO_GLOBAL_S = 0.1


class FonteConfig(BaseModel):
    """Configuracao de uma farmacia independente consultada pelo agregador."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    nome: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=100),
    ]
    host: str = "127.0.0.1"
    porta: Annotated[int, Field(ge=1, le=65535)]


class ConfiguracaoAgregador(BaseModel):
    """Configuracao do servidor agregador, das fontes e do pool de conexoes."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    host: str = "127.0.0.1"
    porta: Annotated[int, Field(ge=0, le=65535)] = 9000
    fontes: Annotated[list[FonteConfig], Field(min_length=1)]
    usar_pool: bool = True
    max_workers: Annotated[int, Field(ge=1, le=256)] = 64
    pool_maximo: Annotated[int, Field(ge=1, le=256)] = 16

    @model_validator(mode="after")
    def _validar_nomes_unicos(self) -> Self:
        nomes = [fonte.nome for fonte in self.fontes]
        if len(set(nomes)) != len(nomes):
            raise ValueError("os nomes das fontes devem ser unicos")
        return self


class _ErroServico(Exception):
    """A farmacia respondeu com status de erro de aplicacao."""


class PoolConexoes:
    """Pool LIFO de conexoes persistentes com uma fonte."""

    def __init__(self, host: str, porta: int, maximo: int) -> None:
        self._host = host
        self._porta = porta
        self._livres: queue.LifoQueue[Conexao] = queue.LifoQueue(maxsize=maximo)
        self._limite = threading.BoundedSemaphore(maximo)
        self._lock = threading.Lock()
        self._criacoes = 0
        self._reusos = 0
        self._fechado = False

    @property
    def criacoes(self) -> int:
        """Quantidade de conexoes novas abertas pelo pool."""
        with self._lock:
            return self._criacoes

    @property
    def reusos(self) -> int:
        """Quantidade de vezes que uma conexao existente foi reutilizada."""
        with self._lock:
            return self._reusos

    @contextmanager
    def conexao(self, timeout_s: float) -> Generator[Conexao, None, None]:
        """Empresta uma conexao respeitando o limite total do pool."""
        with self._lock:
            if self._fechado:
                raise RuntimeError("pool ja foi fechado")
        if not self._limite.acquire(timeout=timeout_s):
            raise TimeoutError("nenhuma conexao livre no pool dentro do prazo")
        try:
            with self._conexao_interna(timeout_s) as conexao:
                yield conexao
        finally:
            self._limite.release()

    @contextmanager
    def _conexao_interna(self, timeout_s: float) -> Generator[Conexao, None, None]:
        try:
            conexao = self._livres.get_nowait()
            with self._lock:
                self._reusos += 1
        except queue.Empty:
            conexao = Conexao.conectar(self._host, self._porta, timeout_s=timeout_s)
            with self._lock:
                self._criacoes += 1
        conexao.ajustar_timeout(timeout_s)
        try:
            yield conexao
        except BaseException:
            conexao.fechar()
            raise
        else:
            fechado = self._esta_fechado()
            if fechado:
                conexao.fechar()
            else:
                try:
                    self._livres.put_nowait(conexao)
                except queue.Full:
                    conexao.fechar()

    def _esta_fechado(self) -> bool:
        with self._lock:
            return self._fechado

    def descartar_ociosas(self) -> int:
        """Fecha as conexoes livres e devolve quantas eram.

        Quando uma fonte reinicia, todas as conexoes ociosas ficam obsoletas
        de uma vez; descarta-las evita gastar as tentativas de cada consulta
        em conexoes que sabidamente nao funcionam.
        """
        descartadas = 0
        while True:
            try:
                conexao = self._livres.get_nowait()
            except queue.Empty:
                return descartadas
            conexao.fechar()
            descartadas += 1

    def fechar(self) -> None:
        """Fecha todas as conexoes livres do pool."""
        with self._lock:
            self._fechado = True
        self.descartar_ociosas()


@dataclass(frozen=True, slots=True)
class _Pedido:
    """Parametros de uma consulta repassados a cada fonte."""

    produtos: Sequence[str]
    quantidades: Sequence[int]
    timeout_s: float
    ordenar: Criterio
    categoria: str | None
    somente_estoque: bool


@dataclass(slots=True)
class _Processada:
    fonte: FonteConfig
    ok: bool
    tempo_ms: float
    itens: list[ResultadoConsolidado] = field(default_factory=list[ResultadoConsolidado])
    resumo: list[ItemFonte] = field(default_factory=list[ItemFonte])
    falha: Falha | None = None


class ServicoAgregador:
    """Regras de negocio e ciclo de vida do agregador."""

    def __init__(self, configuracao: ConfiguracaoAgregador) -> None:
        self._configuracao = configuracao
        self._pools: dict[str, PoolConexoes] = {}
        self._pools_lock = threading.Lock()
        self._executor = ThreadPoolExecutor(
            max_workers=configuracao.max_workers,
            thread_name_prefix="consulta",
        )
        self._contadores_lock = threading.Lock()
        self._consultas = 0
        self._comparacoes = 0
        self._falhas = 0
        self._modo_sequencial = 0
        self._modo_concorrente = 0
        self._servidor: ServidorAgregador | None = None
        self._thread: threading.Thread | None = None
        self._iniciado_em: float | None = None

    @property
    def endereco(self) -> tuple[str, int]:
        """Endereco (host, porta) efetivamente ligado pelo servidor."""
        if self._servidor is None:
            raise RuntimeError("agregador nao esta em execucao")
        host, porta = cast("tuple[str, int]", self._servidor.server_address)
        return host, porta

    @property
    def uptime_s(self) -> float:
        """Tempo, em segundos, desde que o agregador foi iniciado."""
        if self._iniciado_em is None:
            return 0.0
        return max(0.0, time.monotonic() - self._iniciado_em)

    def iniciar(self) -> None:
        """Liga o servidor TCP e inicia a thread de accept."""
        if self._servidor is not None:
            raise RuntimeError("agregador ja esta em execucao")
        self._servidor = ServidorAgregador(
            (self._configuracao.host, self._configuracao.porta), self
        )
        self._iniciado_em = time.monotonic()
        self._thread = threading.Thread(
            target=self._servidor.serve_forever,
            kwargs={"poll_interval": 0.1},
            name="agregador",
            daemon=True,
        )
        self._thread.start()
        logger.info("agregador escutando em %s", self.endereco)

    def parar(self) -> None:
        """Encerra o servidor, o executor e os pools de conexoes."""
        servidor, thread = self._servidor, self._thread
        self._servidor = None
        self._thread = None
        self._iniciado_em = None
        if servidor is not None:
            servidor.shutdown()
            servidor.server_close()
        if thread is not None:
            thread.join(timeout=5.0)
        self._executor.shutdown(wait=True)
        with self._pools_lock:
            pools = list(self._pools.values())
            self._pools.clear()
        for pool in pools:
            pool.fechar()
        logger.info("agregador encerrado")

    def processar(
        self, requisicao: RequisicaoAgregadorBase
    ) -> RespostaConsulta | RespostaPingAgregador | RespostaStats:
        """Executa uma requisicao ja validada e devolve a resposta tipada."""
        if isinstance(requisicao, Consultar):
            return self.consultar(
                [requisicao.produto],
                modo=requisicao.modo,
                timeout_s=requisicao.timeout_s,
                op="consultar",
                ordenar=requisicao.ordenar,
                categoria=requisicao.categoria,
                somente_estoque=requisicao.somente_estoque,
            )
        if isinstance(requisicao, Comparar):
            return self.consultar(
                requisicao.produtos,
                modo=requisicao.modo,
                timeout_s=requisicao.timeout_s,
                op="comparar",
                quantidades=requisicao.quantidades,
                ordenar=requisicao.ordenar,
                categoria=requisicao.categoria,
                somente_estoque=requisicao.somente_estoque,
            )
        if isinstance(requisicao, Stats):
            return self.estatisticas()
        return RespostaPingAgregador(
            horario=datetime.now(UTC).isoformat(timespec="seconds"),
            fontes=len(self._configuracao.fontes),
        )

    def consultar(
        self,
        produtos: Sequence[str],
        *,
        modo: Modo,
        timeout_s: float,
        op: Literal["consultar", "comparar"] = "consultar",
        quantidades: Sequence[int] | None = None,
        ordenar: Criterio = "preco",
        categoria: str | None = None,
        somente_estoque: bool = False,
    ) -> RespostaConsulta:
        """Consulta as fontes no modo escolhido e consolida os resultados.

        ``op`` apenas rotula a resposta (``consultar`` ou ``comparar``); o
        ranking e o melhor preco por item so sao calculados em ``comparar``.
        ``quantidades`` (uma por produto, padrao 1) pondera o total do ranking;
        ``ordenar``, ``categoria`` e ``somente_estoque`` moldam a lista de
        resultados. No modo concorrente, uma fonte que nao responde ate o prazo
        vira falha ``timeout`` e a resposta parcial das demais e devolvida.
        """
        pedido = _Pedido(
            produtos=produtos,
            quantidades=list(quantidades) if quantidades is not None else [1] * len(produtos),
            timeout_s=timeout_s,
            ordenar=ordenar,
            categoria=categoria,
            somente_estoque=somente_estoque,
        )
        inicio = time.perf_counter()
        if modo == "sequencial":
            processadas = [
                self._consultar_fonte(fonte, pedido) for fonte in self._configuracao.fontes
            ]
        else:
            processadas = self._consultar_concorrente(pedido, inicio)
        total_ms = max(0.0, (time.perf_counter() - inicio) * 1000.0)

        falhas = [p.falha for p in processadas if p.falha is not None]
        todos = [item for p in processadas for item in p.itens]
        melhor = min(todos, key=_chave_preco, default=None)
        resultados = sorted(todos, key=_CHAVES_ORDEM[ordenar])[:LIMITE_RESULTADOS]
        tempos_por_fonte = {p.fonte.nome: p.tempo_ms for p in processadas}
        tempos = Tempos(
            total_ms=total_ms,
            por_fonte=tempos_por_fonte,
            sequencial_equivalente_ms=sum(p.tempo_ms for p in processadas),
        )
        ranking = self._ranking(processadas, produtos) if op == "comparar" else None
        melhor_por_item = self._melhor_por_item(processadas, produtos) if op == "comparar" else None
        resposta = RespostaConsulta(
            op=op,
            modo=modo,
            produtos=list(produtos),
            resultados=resultados,
            melhor=melhor,
            por_fonte=[
                ResultadoFonte(
                    fonte=p.fonte.nome,
                    ok=p.ok,
                    tempo_ms=p.tempo_ms,
                    itens=p.resumo,
                )
                for p in processadas
            ],
            falhas=falhas,
            tempos=tempos,
            ranking=ranking,
            melhor_por_item=melhor_por_item,
        )
        self._registrar(modo, op, len(falhas))
        return resposta

    def _consultar_concorrente(self, pedido: _Pedido, inicio: float) -> list[_Processada]:
        """Dispara uma tarefa por fonte e espera ate o prazo global da consulta."""
        fontes = self._configuracao.fontes
        futuros = [self._executor.submit(self._consultar_fonte, fonte, pedido) for fonte in fontes]
        wait(futuros, timeout=pedido.timeout_s + FOLGA_PRAZO_GLOBAL_S)
        processadas: list[_Processada] = []
        for fonte, futuro in zip(fontes, futuros, strict=True):
            if futuro.done():
                processadas.append(futuro.result())
                continue
            futuro.cancel()
            decorrido_ms = max(0.0, (time.perf_counter() - inicio) * 1000.0)
            logger.warning("prazo global esgotado para a fonte %s", fonte.nome)
            processadas.append(
                _Processada(
                    fonte=fonte,
                    ok=False,
                    tempo_ms=decorrido_ms,
                    falha=Falha(
                        fonte=fonte.nome,
                        tipo="timeout",
                        erro="timeout: a fonte nao respondeu dentro do prazo da consulta",
                    ),
                )
            )
        return processadas

    def estatisticas(self) -> RespostaStats:
        """Devolve contadores de uso, modos, falhas e reuso do pool."""
        with self._pools_lock:
            pools = list(self._pools.values())
        with self._contadores_lock:
            consultas = self._consultas
            comparacoes = self._comparacoes
            falhas = self._falhas
            modo_sequencial = self._modo_sequencial
            modo_concorrente = self._modo_concorrente
        return RespostaStats(
            uptime_s=self.uptime_s,
            consultas=consultas,
            comparacoes=comparacoes,
            falhas=falhas,
            modo_sequencial=modo_sequencial,
            modo_concorrente=modo_concorrente,
            pool_criacoes=sum(pool.criacoes for pool in pools),
            pool_reusos=sum(pool.reusos for pool in pools),
            usar_pool=self._configuracao.usar_pool,
            max_workers=self._configuracao.max_workers,
            fontes=[fonte.nome for fonte in self._configuracao.fontes],
        )

    def _registrar(self, modo: Modo, op: str, falhas: int) -> None:
        with self._contadores_lock:
            self._consultas += 1
            if op == "comparar":
                self._comparacoes += 1
            self._falhas += falhas
            if modo == "sequencial":
                self._modo_sequencial += 1
            else:
                self._modo_concorrente += 1

    def _pool(self, fonte: FonteConfig) -> PoolConexoes:
        with self._pools_lock:
            pool = self._pools.get(fonte.nome)
            if pool is None:
                pool = PoolConexoes(fonte.host, fonte.porta, self._configuracao.pool_maximo)
                self._pools[fonte.nome] = pool
            return pool

    def _consultar_fonte(self, fonte: FonteConfig, pedido: _Pedido) -> _Processada:
        inicio = time.perf_counter()
        try:
            respostas = self._buscar_em_todas_as_consultas(fonte, pedido)
        except Exception as exc:  # noqa: BLE001 - falha de uma fonte vira dado do resultado
            tipo, mensagem = _classificar_erro(exc)
            logger.warning("falha na fonte %s (%s): %s", fonte.nome, tipo, mensagem)
            return _Processada(
                fonte=fonte,
                ok=False,
                tempo_ms=max(0.0, (time.perf_counter() - inicio) * 1000.0),
                falha=Falha(fonte=fonte.nome, tipo=tipo, erro=mensagem),
            )

        itens: list[ResultadoConsolidado] = []
        resumo: list[ItemFonte] = []
        for consulta, quantidade, resposta in zip(
            pedido.produtos, pedido.quantidades, respostas, strict=True
        ):
            for produto in resposta.resultados:
                itens.append(
                    ResultadoConsolidado(
                        fonte=fonte.nome,
                        consulta=consulta,
                        nome=produto.nome,
                        categoria=produto.categoria,
                        preco_centavos=produto.preco_centavos,
                        estoque=produto.estoque,
                    )
                )
            if resposta.resultados:
                melhor = min(
                    resposta.resultados,
                    key=lambda produto: (produto.preco_centavos, produto.nome),
                )
                resumo.append(
                    ItemFonte(
                        consulta=consulta,
                        nome=melhor.nome,
                        preco_centavos=melhor.preco_centavos,
                        quantidade=quantidade,
                    )
                )
        return _Processada(
            fonte=fonte,
            ok=True,
            tempo_ms=max(0.0, (time.perf_counter() - inicio) * 1000.0),
            itens=itens,
            resumo=resumo,
        )

    def _buscar_em_todas_as_consultas(
        self,
        fonte: FonteConfig,
        pedido: _Pedido,
    ) -> list[RespostaBusca]:
        prazo: float | None = None

        def buscar(conexao: Conexao) -> list[RespostaBusca]:
            nonlocal prazo
            if prazo is None:
                prazo = time.monotonic() + pedido.timeout_s
            respostas: list[RespostaBusca] = []
            for produto in pedido.produtos:
                restante = prazo - time.monotonic()
                if restante <= 0:
                    raise TimeoutError("prazo da fonte esgotado")
                conexao.ajustar_timeout(restante)
                respostas.append(self._buscar_um(conexao, produto, pedido, prazo))
            return respostas

        if not self._configuracao.usar_pool:
            with Conexao.conectar(fonte.host, fonte.porta, timeout_s=pedido.timeout_s) as conexao:
                return buscar(conexao)

        pool = self._pool(fonte)
        ultimo: BaseException | None = None
        for tentativa in range(MAXIMO_TENTATIVAS_POOL):
            try:
                with pool.conexao(pedido.timeout_s) as conexao:
                    return buscar(conexao)
            except TimeoutError:
                raise
            except (ConexaoEncerrada, ConnectionError, OSError) as exc:
                ultimo = exc
                if tentativa + 1 < MAXIMO_TENTATIVAS_POOL:
                    descartadas = pool.descartar_ociosas()
                    logger.info(
                        "reciclando conexao com %s (%d ociosas descartadas): %s",
                        fonte.nome,
                        descartadas,
                        exc,
                    )
                    continue
                raise
        assert ultimo is not None
        raise ultimo

    @staticmethod
    def _buscar_um(
        conexao: Conexao, produto: str, pedido: _Pedido, deadline: float
    ) -> RespostaBusca:
        mensagem: dict[str, object] = {"op": "buscar", "produto": produto}
        if pedido.ordenar != "preco":
            mensagem["ordenar"] = pedido.ordenar
        if pedido.categoria is not None:
            mensagem["categoria"] = pedido.categoria
        if pedido.somente_estoque:
            mensagem["somente_estoque"] = True
        conexao.enviar(mensagem)
        bruto = conexao.receber(deadline=deadline)
        if bruto.get("status") == "erro":
            raise _ErroServico(str(bruto.get("erro", "erro na farmacia")))
        try:
            return RespostaBusca.model_validate(bruto)
        except ValidationError as exc:
            raise ErroProtocolo(f"resposta invalida da farmacia: {exc}") from exc

    @staticmethod
    def _ranking(
        processadas: Sequence[_Processada],
        produtos: Sequence[str],
    ) -> list[RankingFonte]:
        ranking: list[RankingFonte] = []
        for processada in processadas:
            if not processada.ok:
                continue
            encontrados = {item.consulta for item in processada.resumo}
            faltantes = [
                produto for produto in dict.fromkeys(produtos) if produto not in encontrados
            ]
            ranking.append(
                RankingFonte(
                    fonte=processada.fonte.nome,
                    total_centavos=sum(
                        item.preco_centavos * item.quantidade for item in processada.resumo
                    ),
                    completo=not faltantes,
                    itens_faltantes=faltantes,
                )
            )
        ranking.sort(key=lambda item: (not item.completo, item.total_centavos, item.fonte))
        return ranking

    @staticmethod
    def _melhor_por_item(
        processadas: Sequence[_Processada],
        produtos: Sequence[str],
    ) -> list[MelhorItem]:
        melhores: list[MelhorItem] = []
        for produto in produtos:
            candidatos = [
                (item.preco_centavos, item.nome, processada.fonte.nome, item.quantidade)
                for processada in processadas
                if processada.ok
                for item in processada.resumo
                if item.consulta == produto
            ]
            if candidatos:
                preco, nome, fonte, quantidade = min(candidatos)
                melhores.append(
                    MelhorItem(
                        consulta=produto,
                        fonte=fonte,
                        nome=nome,
                        preco_centavos=preco,
                        quantidade=quantidade,
                    )
                )
        return melhores


def _chave_preco(item: ResultadoConsolidado) -> tuple[int, str, str]:
    return item.preco_centavos, item.nome, item.fonte


def _chave_nome(item: ResultadoConsolidado) -> tuple[str, int, str]:
    return item.nome, item.preco_centavos, item.fonte


def _chave_estoque(item: ResultadoConsolidado) -> tuple[int, int, str, str]:
    return -item.estoque, item.preco_centavos, item.nome, item.fonte


_CHAVES_ORDEM: dict[Criterio, Callable[[ResultadoConsolidado], tuple[int | str, ...]]] = {
    "preco": _chave_preco,
    "nome": _chave_nome,
    "estoque": _chave_estoque,
}


def _classificar_erro(exc: BaseException) -> tuple[TipoFalha, str]:
    if isinstance(exc, TimeoutError):
        return "timeout", f"timeout ao consultar a fonte: {exc}"
    if isinstance(exc, ConexaoEncerrada):
        return "conexao", f"conexao encerrada: {exc}"
    if isinstance(exc, (ConnectionError, OSError)):
        return "conexao", f"falha de conexao: {exc}"
    if isinstance(exc, ErroProtocolo):
        return "protocolo", f"protocolo invalido: {exc}"
    if isinstance(exc, _ErroServico):
        return "servico", f"erro retornado pela fonte: {exc}"
    return "servico", f"erro inesperado: {exc}"


class ServidorAgregador(socketserver.ThreadingTCPServer):
    """Servidor TCP multithread que atende clientes do agregador."""

    allow_reuse_address = True
    daemon_threads = True
    request_queue_size = 256

    def __init__(self, endereco: tuple[str, int], servico: ServicoAgregador) -> None:
        self.servico = servico
        super().__init__(endereco, HandlerAgregador)


class HandlerAgregador(socketserver.BaseRequestHandler):
    """Atende uma conexao de cliente, aceitando varias requisicoes."""

    def handle(self) -> None:
        """Loop de leitura, validacao e resposta de mensagens do cliente."""
        servidor = cast("ServidorAgregador", self.server)
        soquete = cast("socket.socket", self.request)
        try:
            conexao = Conexao(soquete, timeout_s=300.0)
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
                requisicao = validar_requisicao_agregador(mensagem)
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
                logger.exception("erro ao processar requisicao no agregador")
                if not self._enviar(
                    conexao,
                    RespostaErro(codigo="interno", erro="erro interno do agregador"),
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
