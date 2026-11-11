"""Experimentos obrigatorios do Tema 5 e geracao de tabelas/graficos.

Cada cenario sobe quatro farmacias e o agregador como **processos
independentes** (``sd-tema5 farmacia`` e ``sd-tema5 agregador``), em portas TCP
distintas, exatamente como na demonstracao.  A latencia artificial de cada
cenario e passada por linha de comando as farmacias, e o experimento de falha
derruba um processo com SIGKILL no meio de uma consulta.  O processo do
experimento atua apenas como gerador de carga (clientes TCP).
"""

from __future__ import annotations

import json
import os
import platform
import sys
import tempfile
import threading
import time
from collections.abc import Generator, Mapping, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from sd_tema5.cliente import ClienteAgregador
from sd_tema5.dados import FARMACIAS
from sd_tema5.demo import Servicos, servicos_em_processos
from sd_tema5.estatistica import (
    EstatisticasTempo,
    calcular_estatisticas,
    formatar_tabela_markdown,
)
from sd_tema5.graficos import gerar_graficos, gerar_graficos_extras
from sd_tema5.mensagens import RespostaConsulta

LATENCIAS_EXPERIMENTO_3: tuple[float, ...] = (0.0, 25.0, 50.0, 100.0, 200.0)
LATENCIA_CLIENTES_MS = 50.0
# Experimento 5: as farmacias levam 400 ms para responder; a farmacia D e morta
# aos 100 ms, quando a consulta ainda esta em andamento nas quatro fontes.
LATENCIA_FALHA_MS = 400.0
ATRASO_QUEDA_S = 0.1
LATENCIA_FONTE_LENTA_MS = 1500.0
TIMEOUT_FONTE_LENTA_S = 0.2
# Experimento 6: cada farmacia com uma latencia diferente, mais jitter.
LATENCIAS_HETEROGENEAS_MS: dict[str, float] = {"a": 30.0, "b": 80.0, "c": 150.0, "d": 300.0}
JITTER_HETEROGENEO_MS = 10.0
# Experimento 8: tamanho do executor do agregador sob carga fixa de clientes.
WORKERS_EXPERIMENTO_8: tuple[int, ...] = (4, 8, 16, 32, 64)
CLIENTES_EXPERIMENTO_8 = 16
RODADAS_PADRAO = 3
PORTA_BASE_EXPERIMENTOS = 19100
HOST = "127.0.0.1"


@dataclass(frozen=True, slots=True)
class ResultadoBaseline:
    """Tempos dos experimentos 1 e 2, sem latencia artificial."""

    repeticoes: int
    sequencial: EstatisticasTempo
    concorrente: EstatisticasTempo


@dataclass(frozen=True, slots=True)
class ResultadoLatencia:
    """Tempos sequencial e concorrente para uma latencia artificial."""

    latencia_ms: float
    sequencial: EstatisticasTempo
    concorrente: EstatisticasTempo
    speedup: float


@dataclass(frozen=True, slots=True)
class ResultadoClientes:
    """Vazao e latencia para uma quantidade de clientes simultaneos.

    ``consultas``, ``wall_s`` e ``throughput_qps`` sao medias de ``rodadas``
    execucoes independentes; ``throughput_ic95`` e a meia-largura do IC95%.
    """

    clientes: int
    consultas: int
    wall_s: float
    throughput_qps: float
    latencia: EstatisticasTempo
    erros: int
    rodadas: int = 1
    throughput_ic95: float = 0.0


@dataclass(frozen=True, slots=True)
class ResultadoHeterogeneo:
    """Experimento 6: latencias diferentes por farmacia (soma x maximo)."""

    latencias_ms: dict[str, float]
    jitter_ms: float
    sequencial: EstatisticasTempo
    concorrente: EstatisticasTempo
    soma_teorica_ms: float
    maximo_teorico_ms: float
    speedup: float
    speedup_teorico: float


@dataclass(frozen=True, slots=True)
class ResultadoPool:
    """Experimento 7: agregador com e sem pool de conexoes."""

    configuracao: str
    sequencial: EstatisticasTempo
    concorrente: EstatisticasTempo
    conexoes_abertas: int
    conexoes_reutilizadas: int


@dataclass(frozen=True, slots=True)
class ResultadoExecutor:
    """Experimento 8: vazao com um executor de ``max_workers`` threads."""

    max_workers: int
    clientes: int
    throughput_qps: float
    throughput_ic95: float
    teorico_qps: float
    latencia: EstatisticasTempo
    erros: int


@dataclass(frozen=True, slots=True)
class ResultadoFalha:
    """Comportamento observado no experimento de indisponibilidade."""

    cenario: str
    resultados: int
    falhas: int
    tipos: str
    total_ms: float
    deteccao_ms: float | None


@dataclass(frozen=True, slots=True)
class RelatorioDados:
    """Todos os dados coletados, serializados em ``experimentos.json``."""

    ambiente: dict[str, str | int]
    baseline: ResultadoBaseline
    latencias: list[ResultadoLatencia]
    clientes: list[ResultadoClientes]
    falhas: list[ResultadoFalha]
    heterogeneo: ResultadoHeterogeneo
    pool: list[ResultadoPool]
    executor: list[ResultadoExecutor]


@dataclass(frozen=True, slots=True)
class RelatorioExperimentos:
    """Caminhos e resumo dos artefatos produzidos pela execucao."""

    resumo: str
    json_path: Path
    tabelas_path: Path
    relatorio_path: Path
    graficos: list[Path] = field(default_factory=list[Path])

    def __str__(self) -> str:
        return self.resumo


@dataclass
class _EstadoClientes:
    barreira: threading.Barrier
    trava: threading.Lock
    latencias: list[float]
    erros: int = 0


def _trabalhar_cliente(
    estado: _EstadoClientes,
    host: str,
    porta: int,
    consultas: int,
) -> None:
    cliente = ClienteAgregador(host, porta, timeout_s=15.0)
    try:
        estado.barreira.wait(timeout=10.0)
        for _ in range(consultas):
            inicio = time.perf_counter()
            try:
                cliente.consultar("dipirona", modo="concorrente", timeout_s=10.0)
            except (OSError, RuntimeError, ValueError):
                with estado.trava:
                    estado.erros += 1
                continue
            with estado.trava:
                estado.latencias.append((time.perf_counter() - inicio) * 1000.0)
    finally:
        cliente.fechar()


@contextmanager
def cenario_em_processos(
    raiz: Path,
    logs: Path,
    nome: str,
    *,
    latencia_ms: float = 0.0,
    latencias_por_farmacia: Mapping[str, float] | None = None,
    jitter_ms: float = 0.0,
    max_workers: int | None = None,
    sem_pool: bool = False,
) -> Generator[Servicos, None, None]:
    """Sobe quatro farmacias e o agregador em processos para um cenario."""
    with servicos_em_processos(
        raiz / nome / "dados",
        porta_base=PORTA_BASE_EXPERIMENTOS,
        latencia_ms=latencia_ms,
        latencias_por_farmacia=latencias_por_farmacia,
        jitter_ms=jitter_ms,
        logs_dir=logs / nome,
        max_workers=max_workers,
        pool_maximo=32,
        sem_pool=sem_pool,
    ) as servicos:
        yield servicos


def _consultar(cliente: ClienteAgregador, modo: str, timeout_s: float = 10.0) -> float:
    resposta = cliente.consultar(
        "dipirona",
        modo="sequencial" if modo == "sequencial" else "concorrente",
        timeout_s=timeout_s,
    )
    return resposta.tempos.total_ms


def _aquecer(cliente: ClienteAgregador, rodadas: int = 3) -> None:
    """Abre as conexoes do pool e aquece o interpretador antes de medir."""
    for _ in range(rodadas):
        _consultar(cliente, "sequencial")
        _consultar(cliente, "concorrente")


def _medir_pares(cliente: ClienteAgregador, repeticoes: int) -> tuple[list[float], list[float]]:
    """Mede sequencial e concorrente alternando a ordem para reduzir vies."""
    tempos_seq: list[float] = []
    tempos_conc: list[float] = []
    for repeticao in range(repeticoes):
        if repeticao % 2 == 0:
            tempos_seq.append(_consultar(cliente, "sequencial"))
            tempos_conc.append(_consultar(cliente, "concorrente"))
        else:
            tempos_conc.append(_consultar(cliente, "concorrente"))
            tempos_seq.append(_consultar(cliente, "sequencial"))
    return tempos_seq, tempos_conc


def _experimentos_baseline_e_latencia(
    raiz: Path,
    logs: Path,
    repeticoes: int,
    repeticoes_latencia: int,
) -> tuple[ResultadoBaseline, list[ResultadoLatencia]]:
    """Experimentos 1, 2 e 3: um conjunto novo de processos por latencia."""
    baseline: ResultadoBaseline | None = None
    latencias: list[ResultadoLatencia] = []
    for latencia in LATENCIAS_EXPERIMENTO_3:
        with (
            cenario_em_processos(
                raiz, logs, f"latencia-{latencia:.0f}ms", latencia_ms=latencia
            ) as servicos,
            ClienteAgregador(HOST, servicos.porta_agregador, timeout_s=30.0) as cliente,
        ):
            _aquecer(cliente)
            if latencia == 0.0:
                seq_base, conc_base = _medir_pares(cliente, repeticoes)
                baseline = ResultadoBaseline(
                    repeticoes=repeticoes,
                    sequencial=calcular_estatisticas(seq_base),
                    concorrente=calcular_estatisticas(conc_base),
                )
            tempos_seq, tempos_conc = _medir_pares(cliente, repeticoes_latencia)
        seq = calcular_estatisticas(tempos_seq)
        conc = calcular_estatisticas(tempos_conc)
        latencias.append(
            ResultadoLatencia(
                latencia_ms=latencia,
                sequencial=seq,
                concorrente=conc,
                speedup=seq.media_ms / conc.media_ms if conc.media_ms > 0 else 0.0,
            )
        )
    if baseline is None:
        raise RuntimeError("a latencia 0 ms deve constar em LATENCIAS_EXPERIMENTO_3")
    return baseline, latencias


@dataclass(frozen=True, slots=True)
class _Rodada:
    consultas: int
    wall_s: float
    latencias: list[float]
    erros: int

    @property
    def throughput_qps(self) -> float:
        return self.consultas / self.wall_s


def _rodada_de_clientes(porta: int, numero: int, consultas_por_cliente: int) -> _Rodada:
    """Dispara ``numero`` clientes ao mesmo tempo e mede o tempo da rodada inteira."""
    estado = _EstadoClientes(
        barreira=threading.Barrier(numero + 1),
        trava=threading.Lock(),
        latencias=[],
    )
    threads = [
        threading.Thread(
            target=_trabalhar_cliente,
            args=(estado, HOST, porta, consultas_por_cliente),
            daemon=True,
        )
        for _ in range(numero)
    ]
    for thread in threads:
        thread.start()
    estado.barreira.wait(timeout=30.0)
    inicio = time.perf_counter()
    for thread in threads:
        thread.join(timeout=60.0)
    wall_s = max(0.001, time.perf_counter() - inicio)
    return _Rodada(
        consultas=numero * consultas_por_cliente,
        wall_s=wall_s,
        latencias=estado.latencias,
        erros=estado.erros,
    )


def _vazao_media(rodadas: Sequence[_Rodada]) -> tuple[float, float]:
    """Media e meia-largura do IC95% da vazao entre rodadas independentes."""
    estatistica = calcular_estatisticas([rodada.throughput_qps for rodada in rodadas])
    return estatistica.media_ms, estatistica.ic95_ms


def _latencia_das_rodadas(rodadas: Sequence[_Rodada]) -> EstatisticasTempo:
    latencias = [valor for rodada in rodadas for valor in rodada.latencias]
    return calcular_estatisticas(latencias or [0.0])


def _experimento_clientes(
    raiz: Path,
    logs: Path,
    numeros_de_clientes: Sequence[int],
    consultas_por_cliente: int,
    rodadas: int,
) -> list[ResultadoClientes]:
    """Experimento 4: varios clientes simultaneos contra o agregador."""
    resultados: list[ResultadoClientes] = []
    with cenario_em_processos(raiz, logs, "clientes", latencia_ms=LATENCIA_CLIENTES_MS) as servicos:
        porta = servicos.porta_agregador
        with ClienteAgregador(HOST, porta, timeout_s=30.0) as cliente:
            _aquecer(cliente)
        for numero in numeros_de_clientes:
            execucoes = [
                _rodada_de_clientes(porta, numero, consultas_por_cliente) for _ in range(rodadas)
            ]
            vazao, ic95 = _vazao_media(execucoes)
            resultados.append(
                ResultadoClientes(
                    clientes=numero,
                    consultas=numero * consultas_por_cliente,
                    wall_s=sum(rodada.wall_s for rodada in execucoes) / len(execucoes),
                    throughput_qps=vazao,
                    latencia=_latencia_das_rodadas(execucoes),
                    erros=sum(rodada.erros for rodada in execucoes),
                    rodadas=rodadas,
                    throughput_ic95=ic95,
                )
            )
    return resultados


def _experimento_heterogeneo(raiz: Path, logs: Path, repeticoes: int) -> ResultadoHeterogeneo:
    """Experimento 6: cada farmacia com latencia propria e jitter."""
    with (
        cenario_em_processos(
            raiz,
            logs,
            "heterogeneo",
            latencias_por_farmacia=LATENCIAS_HETEROGENEAS_MS,
            jitter_ms=JITTER_HETEROGENEO_MS,
        ) as servicos,
        ClienteAgregador(HOST, servicos.porta_agregador, timeout_s=30.0) as cliente,
    ):
        _aquecer(cliente)
        tempos_seq, tempos_conc = _medir_pares(cliente, repeticoes)
    seq = calcular_estatisticas(tempos_seq)
    conc = calcular_estatisticas(tempos_conc)
    soma = sum(LATENCIAS_HETEROGENEAS_MS.values())
    maximo = max(LATENCIAS_HETEROGENEAS_MS.values())
    return ResultadoHeterogeneo(
        latencias_ms=dict(LATENCIAS_HETEROGENEAS_MS),
        jitter_ms=JITTER_HETEROGENEO_MS,
        sequencial=seq,
        concorrente=conc,
        soma_teorica_ms=soma,
        maximo_teorico_ms=maximo,
        speedup=seq.media_ms / conc.media_ms if conc.media_ms > 0 else 0.0,
        speedup_teorico=soma / maximo,
    )


def _experimento_pool(raiz: Path, logs: Path, repeticoes: int) -> list[ResultadoPool]:
    """Experimento 7: o mesmo agregador com o pool ligado e desligado (sem latencia)."""
    resultados: list[ResultadoPool] = []
    for rotulo, sem_pool in (
        ("Com pool de conexões", False),
        ("Sem pool (conexão por consulta)", True),
    ):
        with (
            cenario_em_processos(
                raiz, logs, "pool-desligado" if sem_pool else "pool-ligado", sem_pool=sem_pool
            ) as servicos,
            ClienteAgregador(HOST, servicos.porta_agregador, timeout_s=30.0) as cliente,
        ):
            _aquecer(cliente)
            tempos_seq, tempos_conc = _medir_pares(cliente, repeticoes)
            stats = cliente.stats()
        # Sem pool, cada consulta a cada fonte abre (e fecha) uma conexao propria.
        abertas = stats.consultas * len(stats.fontes) if sem_pool else stats.pool_criacoes
        resultados.append(
            ResultadoPool(
                configuracao=rotulo,
                sequencial=calcular_estatisticas(tempos_seq),
                concorrente=calcular_estatisticas(tempos_conc),
                conexoes_abertas=abertas,
                conexoes_reutilizadas=stats.pool_reusos,
            )
        )
    return resultados


def _experimento_executor(
    raiz: Path,
    logs: Path,
    workers: Sequence[int],
    consultas_por_cliente: int,
    rodadas: int,
) -> list[ResultadoExecutor]:
    """Experimento 8: vazao com 16 clientes e executores de tamanhos diferentes."""
    latencia_s = LATENCIA_CLIENTES_MS / 1000.0
    resultados: list[ResultadoExecutor] = []
    for max_workers in workers:
        with cenario_em_processos(
            raiz,
            logs,
            f"executor-{max_workers}",
            latencia_ms=LATENCIA_CLIENTES_MS,
            max_workers=max_workers,
        ) as servicos:
            porta = servicos.porta_agregador
            with ClienteAgregador(HOST, porta, timeout_s=30.0) as cliente:
                _aquecer(cliente)
            execucoes = [
                _rodada_de_clientes(porta, CLIENTES_EXPERIMENTO_8, consultas_por_cliente)
                for _ in range(rodadas)
            ]
        vazao, ic95 = _vazao_media(execucoes)
        # Cada consulta ocupa uma thread do executor por farmacia durante a latencia;
        # a vazao nao passa de max_workers / (fontes * latencia) nem de clientes / latencia.
        consultas_simultaneas = min(CLIENTES_EXPERIMENTO_8, max_workers / len(FARMACIAS))
        resultados.append(
            ResultadoExecutor(
                max_workers=max_workers,
                clientes=CLIENTES_EXPERIMENTO_8,
                throughput_qps=vazao,
                throughput_ic95=ic95,
                teorico_qps=consultas_simultaneas / latencia_s,
                latencia=_latencia_das_rodadas(execucoes),
                erros=sum(rodada.erros for rodada in execucoes),
            )
        )
    return resultados


def _resumir_falha(cenario: str, resposta: RespostaConsulta) -> ResultadoFalha:
    """Transforma a resposta de uma consulta em uma linha da tabela de falhas."""
    nomes_com_falha = {falha.fonte for falha in resposta.falhas}
    deteccao = max(
        (fonte.tempo_ms for fonte in resposta.por_fonte if fonte.fonte in nomes_com_falha),
        default=None,
    )
    return ResultadoFalha(
        cenario=cenario,
        resultados=len(resposta.resultados),
        falhas=len(resposta.falhas),
        tipos=", ".join(sorted({falha.tipo for falha in resposta.falhas})) or "nenhum",
        total_ms=resposta.tempos.total_ms,
        deteccao_ms=deteccao,
    )


def consulta_com_queda(
    cliente: ClienteAgregador,
    servicos: Servicos,
    identificador: str,
) -> RespostaConsulta:
    """Consulta as quatro fontes e mata uma delas com SIGKILL no meio da consulta."""
    temporizador = threading.Timer(
        ATRASO_QUEDA_S, servicos.derrubar_farmacia, args=(identificador,)
    )
    temporizador.start()
    try:
        return cliente.consultar("dipirona", modo="concorrente", timeout_s=5.0)
    finally:
        temporizador.join()


def _experimento_falhas(raiz: Path, logs: Path) -> list[ResultadoFalha]:
    """Experimento 5: fonte lenta, fonte morta durante a consulta e recuperacao."""
    resultados: list[ResultadoFalha] = []

    with (
        cenario_em_processos(
            raiz, logs, "falha-lenta", latencias_por_farmacia={"d": LATENCIA_FONTE_LENTA_MS}
        ) as servicos,
        ClienteAgregador(HOST, servicos.porta_agregador, timeout_s=10.0) as cliente,
    ):
        resposta = cliente.consultar(
            "dipirona", modo="concorrente", timeout_s=TIMEOUT_FONTE_LENTA_S
        )
        resultados.append(
            _resumir_falha(
                f"Fonte lenta (D com {LATENCIA_FONTE_LENTA_MS:.0f} ms, "
                f"timeout de {TIMEOUT_FONTE_LENTA_S * 1000:.0f} ms)",
                resposta,
            )
        )

    with (
        cenario_em_processos(raiz, logs, "falha-queda", latencia_ms=LATENCIA_FALHA_MS) as servicos,
        ClienteAgregador(HOST, servicos.porta_agregador, timeout_s=10.0) as cliente,
    ):
        _aquecer(cliente, rodadas=1)
        resposta = cliente.consultar("dipirona", modo="concorrente", timeout_s=5.0)
        resultados.append(_resumir_falha("Referência (4 fontes saudáveis)", resposta))

        resposta = consulta_com_queda(cliente, servicos, "d")
        resultados.append(
            _resumir_falha(
                f"Fonte D morta (SIGKILL) aos {ATRASO_QUEDA_S * 1000:.0f} ms, durante a consulta",
                resposta,
            )
        )

        resposta = cliente.consultar("dipirona", modo="concorrente", timeout_s=5.0)
        resultados.append(_resumir_falha("Nova consulta, fonte D ainda fora do ar", resposta))

        servicos.reiniciar_farmacia("d", latencia_ms=LATENCIA_FALHA_MS)
        resposta = cliente.consultar("dipirona", modo="concorrente", timeout_s=5.0)
        resultados.append(_resumir_falha("Fonte D reiniciada", resposta))
    return resultados


def _tabelas(dados: RelatorioDados) -> str:
    return "\n\n".join(
        [
            "## Experimentos 1 e 2 - baseline sem latência artificial\n\n"
            + _tabela_baseline(dados),
            "## Experimento 3 - latência artificial\n\n" + _tabela_latencia(dados),
            "## Experimento 4 - múltiplos clientes (latência de 50 ms)\n\n"
            + _tabela_clientes(dados),
            "## Experimento 5 - indisponibilidade e lentidão\n\n" + _tabela_falhas(dados),
            "## Experimento 6 - latências diferentes por farmácia\n\n" + _tabela_heterogeneo(dados),
            "## Experimento 7 - pool de conexões ligado e desligado\n\n" + _tabela_pool(dados),
            "## Experimento 8 - saturação do executor\n\n" + _tabela_executor(dados),
        ]
    )


def _mais_ou_menos(estatistica: EstatisticasTempo) -> str:
    return f"{estatistica.media_ms:.2f} ± {estatistica.ic95_ms:.2f}"


def _frase_pool(dados: RelatorioDados) -> str:
    """Compara com e sem pool, afirmando diferenca so quando os IC95% nao se sobrepoem."""
    com, sem = dados.pool[0], dados.pool[1]
    partes: list[str] = []
    for modo, a, b in (
        ("concorrente", com.concorrente, sem.concorrente),
        ("sequencial", com.sequencial, sem.sequencial),
    ):
        diferenca = b.media_ms - a.media_ms
        separados = abs(diferenca) > a.ic95_ms + b.ic95_ms
        if separados and diferenca > 0:
            partes.append(
                f"no modo {modo}, abrir uma conexão por consulta custou "
                f"{diferenca:.2f} ms a mais ({_mais_ou_menos(b)} ms sem pool contra "
                f"{_mais_ou_menos(a)} ms com pool; os intervalos de confiança não se sobrepõem)"
            )
        else:
            partes.append(
                f"no modo {modo}, a diferença ({diferenca:+.2f} ms) ficou dentro do ruído "
                "estatístico (os intervalos de confiança se sobrepõem)"
            )
    return "; ".join(partes)


def _frase_baseline(dados: RelatorioDados) -> str:
    """Descreve o baseline sem latencia conforme o que foi medido."""
    seq, conc = dados.baseline.sequencial, dados.baseline.concorrente
    diferenca = seq.media_ms - conc.media_ms
    separados = abs(diferenca) > seq.ic95_ms + conc.ic95_ms
    comeco = (
        f"Sem latência artificial as consultas levam menos de 1 ms ({seq.media_ms:.2f} ms "
        f"sequencial, {conc.media_ms:.2f} ms concorrente), então a diferença absoluta é mínima."
    )
    if separados and diferenca > 0:
        return (
            f"{comeco} Mesmo assim o concorrente foi {diferenca:.2f} ms mais rápido, "
            "com intervalos de confiança separados: cada fonte ainda faz trabalho real "
            "(rede e SQLite), e as quatro consultas se sobrepõem. O ganho grande "
            "aparece quando a latência de cada fonte é independente (experimento 3)."
        )
    if separados:
        return (
            f"{comeco} Aqui o custo de threads e coordenação deixou o concorrente "
            f"{-diferenca:.2f} ms mais lento; o ganho aparece com latência independente "
            "por fonte (experimento 3)."
        )
    return (
        f"{comeco} A diferença está dentro do ruído estatístico; o ganho aparece "
        "com latência independente por fonte (experimento 3)."
    )


def _relatorio_markdown(
    dados: RelatorioDados,
    graficos: Sequence[Path],
    gerado_em: str,
    prefixo_graficos: str,
) -> str:
    ambiente = dados.ambiente
    relativo = prefixo_graficos
    pool_com, pool_sem = dados.pool[0], dados.pool[1]
    primeiro, ultimo = dados.executor[0], dados.executor[-1]
    clientes_max = max(dados.clientes, key=lambda item: item.clientes)
    return f"""# Experimentos - Tema 5

Relatório gerado automaticamente em {gerado_em}.

## Ambiente de execução

- Python: {ambiente["python"]}
- Plataforma: {ambiente["plataforma"]}
- CPUs lógicas: {ambiente["cpus"]}
- Comunicação: sockets TCP reais, em portas distintas da máquina local
- Processos: cada farmácia e o agregador são processos separados (`sd-tema5 farmacia`
  e `sd-tema5 agregador`); o processo do experimento apenas gera carga como cliente
- Banco: SQLite em modo somente leitura, WAL + `synchronous=NORMAL` na semeadura
- Nenhum cache de resultados entre requisições

## Metodologia

Os cinco experimentos obrigatórios e três complementares seguem a especificação do
trabalho. Cada cenário sobe um conjunto novo de **cinco processos** (quatro farmácias
e o agregador), em portas TCP distintas, exatamente como na demonstração; ao final,
todos são encerrados. A latência artificial de cada cenário é passada às farmácias por
linha de comando (`--latencia-ms`, e `--jitter-ms` no experimento 6) e aplicada dentro
de cada serviço antes da consulta ao SQLite. As medições usam o campo `tempos.total_ms`
calculado no agregador, excluindo o tempo de rede do cliente, e alternam a ordem dos
modos para reduzir viés de aquecimento. Antes de medir, cada cenário executa consultas
de aquecimento que abrem as conexões do pool.

**Rigor estatístico.** As médias de tempo vêm com o intervalo de confiança de 95%
(`±`, distribuição t de Student sobre as repetições). Nos experimentos 4 e 8, cada ponto
é a média de {clientes_max.rodadas} rodadas independentes e o `±` é o IC95% entre rodadas.

### Experimentos 1 e 2 - sequencial vs concorrente

{_tabela_baseline(dados)}

### Experimento 3 - simulação de latência

{_tabela_latencia(dados)}

![Tempo médio por latência]({relativo}/tempo_vs_latencia.png)

![Speedup por latência]({relativo}/speedup_por_latencia.png)

### Experimento 4 - múltiplos clientes

{_tabela_clientes(dados)}

![Vazão com múltiplos clientes]({relativo}/throughput_clientes.png)

### Experimento 5 - indisponibilidade de serviço

{_tabela_falhas(dados)}

![Quando cada falha é percebida]({relativo}/falhas_deteccao.png)

### Experimento 6 - latências diferentes por farmácia (complementar)

{_tabela_heterogeneo(dados)}

![Latências heterogêneas]({relativo}/latencias_heterogeneas.png)

### Experimento 7 - pool de conexões ligado e desligado (complementar)

{_tabela_pool(dados)}

### Experimento 8 - saturação do executor (complementar)

{_tabela_executor(dados)}

![Saturação do executor]({relativo}/saturacao_executor.png)

## Discussão

- Com latência artificial, o tempo sequencial cresce aproximadamente de forma
  linear com a soma das quatro fontes, enquanto o concorrente fica próximo da
  fonte mais lenta. O speedup observado se aproxima do limite teórico de 4x
  quando as latências são iguais, descontados o custo de threads, JSON e agregação.
- {_frase_baseline(dados)}
- Com latências **diferentes** (experimento 6), o limite deixa de ser 4x: o
  sequencial paga a soma ({dados.heterogeneo.soma_teorica_ms:.0f} ms) e o concorrente paga a
  maior latência ({dados.heterogeneo.maximo_teorico_ms:.0f} ms), então o speedup teórico é
  {dados.heterogeneo.speedup_teorico:.2f}x; o observado foi {dados.heterogeneo.speedup:.2f}x. A fonte
  mais lenta domina o tempo da consulta concorrente.
- O experimento com vários clientes mostra que o agregador atende conexões
  simultâneas. Com {clientes_max.clientes} clientes a vazão foi de
  {clientes_max.throughput_qps:.1f} qps. O pool evita o handshake TCP e o executor
  compartilhado evita criar um pool de threads por requisição.
- Experimento 8: cada consulta ocupa uma thread do executor por farmácia durante a
  espera, então a vazão fica limitada a `max_workers / (4 * latência)`. Com
  {primeiro.max_workers} threads a vazão foi de {primeiro.throughput_qps:.1f} qps e com
  {ultimo.max_workers} threads, {ultimo.throughput_qps:.1f} qps (limite teórico de
  {ultimo.teorico_qps:.0f} qps com {CLIENTES_EXPERIMENTO_8} clientes em ciclo fechado). O dimensionamento
  do executor é, portanto, um parâmetro de capacidade, não de correção.
- Experimento 7: {_frase_pool(dados)}. O pool abriu {pool_com.conexoes_abertas} conexões
  contra {pool_sem.conexoes_abertas} sem pool. Cada conexão nova custa o handshake TCP e,
  na farmácia, uma thread de atendimento e uma conexão SQLite (hipótese de causa, não
  isolada por medição); o modo sequencial paga esse custo quatro vezes por consulta.
- A vazão do experimento 4 estabiliza a partir de 16 clientes: o executor padrão tem 64
  threads e cada consulta ocupa 4 delas (uma por farmácia), então só 16 consultas
  avançam ao mesmo tempo; acima disso as demais esperam na fila e a latência média
  sobe (experimento 8 isola esse efeito).
- A indisponibilidade de uma fonte não impede a resposta: o agregador consolida
  as fontes saudáveis e registra a falha. Uma fonte lenta é limitada pelo
  timeout por consulta, sem bloquear as demais, e a falha só é percebida quando
  o prazo vence (coluna "Falha detectada em"). Já uma fonte **morta com SIGKILL
  durante a consulta** é percebida assim que o sistema operacional fecha o
  socket, muito antes do timeout: a consulta termina no tempo das fontes
  saudáveis, com resultado parcial. O pool descarta as conexões quebradas e as
  ociosas (que ficam obsoletas junto), e tenta uma vez uma conexão nova antes de
  reportar a falha; depois que a fonte é reiniciada na mesma porta, a consulta
  seguinte volta a retornar as quatro fontes, sem reiniciar o agregador. Há ainda
  um prazo global por consulta: se algo fora da fonte bloquear (por exemplo, o
  pool sem conexão livre), a fonte vira falha `timeout` e as demais são devolvidas.

## Conclusão

A concorrência com threads reduz o tempo total quando as fontes possuem
latência independente, que é o caso realista de serviços externos. O ganho
tende ao número de fontes (4x) com latências iguais e à razão soma/máximo com
latências diferentes; é limitado por CPU, serialização, contenção e pelo tamanho do
executor. A aplicação também mostra que falhas parciais podem ser tratadas como dados:
o usuário recebe os melhores resultados disponíveis e o sistema informa quais
fontes falharam. O SQLite com índice FTS5, WAL e conexões somente leitura
mantém a consulta leve, sem cache de resultados entre requisições.

## Limitações

- Todos os processos e o gerador de carga rodam na mesma máquina; a rede é o
  loopback, sem perdas nem latência real de rede. A latência é artificial
  (`sleep` dentro da farmácia).
- Os clientes dos experimentos 4 e 8 são threads de um único processo Python e
  compartilham o GIL entre si; com muitos clientes, parte da latência medida
  pode vir do próprio gerador de carga.
- O limite teórico do experimento 8 ignora o custo de CPU; serve como referência
  de ordem de grandeza, não como previsão exata.
- Os números dependem da máquina e da carga do ambiente; a reprodução deve ser
  feita com `uv run sd-tema5 experimentos`.
"""


def _tabela_baseline(dados: RelatorioDados) -> str:
    def linha(nome: str, e: EstatisticasTempo) -> list[object]:
        return [
            nome,
            e.n,
            f"{e.media_ms:.2f}",
            f"{e.ic95_ms:.2f}",
            f"{e.mediana_ms:.2f}",
            f"{e.p95_ms:.2f}",
            f"{e.desvio_ms:.2f}",
        ]

    return formatar_tabela_markdown(
        ["Modo", "n", "Média (ms)", "± IC95 (ms)", "Mediana (ms)", "P95 (ms)", "Desvio (ms)"],
        [
            linha("Sequencial", dados.baseline.sequencial),
            linha("Concorrente", dados.baseline.concorrente),
        ],
    )


def _tabela_latencia(dados: RelatorioDados) -> str:
    return formatar_tabela_markdown(
        ["Latência (ms)", "Sequencial (ms, ± IC95)", "Concorrente (ms, ± IC95)", "Speedup"],
        [
            [
                f"{item.latencia_ms:.0f}",
                _mais_ou_menos(item.sequencial),
                _mais_ou_menos(item.concorrente),
                f"{item.speedup:.2f}x",
            ]
            for item in dados.latencias
        ],
    )


def _tabela_clientes(dados: RelatorioDados) -> str:
    return formatar_tabela_markdown(
        [
            "Clientes",
            "Consultas/rodada",
            "Rodadas",
            "Wall (s)",
            "Throughput (qps, ± IC95)",
            "Latência média (ms)",
            "P95 (ms)",
            "Erros",
        ],
        [
            [
                item.clientes,
                item.consultas,
                item.rodadas,
                f"{item.wall_s:.2f}",
                f"{item.throughput_qps:.1f} ± {item.throughput_ic95:.1f}",
                f"{item.latencia.media_ms:.2f}",
                f"{item.latencia.p95_ms:.2f}",
                item.erros,
            ]
            for item in dados.clientes
        ],
    )


def _tabela_falhas(dados: RelatorioDados) -> str:
    return formatar_tabela_markdown(
        [
            "Cenário",
            "Resultados",
            "Falhas",
            "Tipos",
            "Falha detectada em (ms)",
            "Tempo total (ms)",
        ],
        [
            [
                item.cenario,
                item.resultados,
                item.falhas,
                item.tipos,
                "—" if item.deteccao_ms is None else f"{item.deteccao_ms:.1f}",
                f"{item.total_ms:.2f}",
            ]
            for item in dados.falhas
        ],
    )


def _tabela_heterogeneo(dados: RelatorioDados) -> str:
    h = dados.heterogeneo
    latencias = ", ".join(
        f"{farmacia.nome} {h.latencias_ms[farmacia.identificador]:.0f} ms" for farmacia in FARMACIAS
    )
    tabela = formatar_tabela_markdown(
        ["Modo", "Observado (ms, ± IC95)", "Esperado (ms)", "Esperado = "],
        [
            ["Sequencial", _mais_ou_menos(h.sequencial), f"{h.soma_teorica_ms:.0f}", "soma"],
            ["Concorrente", _mais_ou_menos(h.concorrente), f"{h.maximo_teorico_ms:.0f}", "máximo"],
            ["Speedup", f"{h.speedup:.2f}x", f"{h.speedup_teorico:.2f}x", "soma / máximo"],
        ],
    )
    return f"Latências: {latencias}; jitter de ±{h.jitter_ms:.0f} ms.\n\n{tabela}"


def _tabela_pool(dados: RelatorioDados) -> str:
    return formatar_tabela_markdown(
        [
            "Configuração",
            "Sequencial (ms, ± IC95)",
            "Concorrente (ms, ± IC95)",
            "Conexões TCP abertas",
            "Reutilizadas",
        ],
        [
            [
                item.configuracao,
                _mais_ou_menos(item.sequencial),
                _mais_ou_menos(item.concorrente),
                item.conexoes_abertas,
                item.conexoes_reutilizadas,
            ]
            for item in dados.pool
        ],
    )


def _tabela_executor(dados: RelatorioDados) -> str:
    return formatar_tabela_markdown(
        [
            "Threads do executor",
            "Clientes",
            "Throughput (qps, ± IC95)",
            "Limite teórico (qps)",
            "Latência média (ms)",
            "P95 (ms)",
            "Erros",
        ],
        [
            [
                item.max_workers,
                item.clientes,
                f"{item.throughput_qps:.1f} ± {item.throughput_ic95:.1f}",
                f"{item.teorico_qps:.0f}",
                f"{item.latencia.media_ms:.1f}",
                f"{item.latencia.p95_ms:.1f}",
                item.erros,
            ]
            for item in dados.executor
        ],
    )


def _rotulo_curto(cenario: str) -> str:
    return cenario.split(" (")[0]


def executar_experimentos(
    *,
    saida: Path = Path("resultados"),
    repeticoes: int = 15,
    clientes: Sequence[int] = (1, 2, 4, 8, 16, 32, 64),
    consultas_por_cliente: int = 5,
    rodadas: int = RODADAS_PADRAO,
    workers: Sequence[int] = WORKERS_EXPERIMENTO_8,
) -> RelatorioExperimentos:
    """Executa os cinco experimentos obrigatorios e tres complementares.

    Gera graficos e relatorios. Retorna os caminhos de ``experimentos.json``,
    ``tabelas.md``, ``docs/experimentos.md`` e dos graficos PNG.
    """
    saida = saida.resolve()
    saida.mkdir(parents=True, exist_ok=True)
    graficos_dir = saida / "graficos"
    docs_dir = saida.parent / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    repeticoes_latencia = max(5, repeticoes // 2)

    logs = saida / "logs"
    with tempfile.TemporaryDirectory(prefix="sd-tema5-exp-", dir=saida) as tmp:
        raiz = Path(tmp)
        baseline, latencias = _experimentos_baseline_e_latencia(
            raiz, logs, repeticoes, repeticoes_latencia
        )
        clientes_resultado = _experimento_clientes(
            raiz, logs, clientes, consultas_por_cliente, rodadas
        )
        falhas = _experimento_falhas(raiz, logs)
        heterogeneo = _experimento_heterogeneo(raiz, logs, repeticoes)
        pool = _experimento_pool(raiz, logs, repeticoes * 2)
        executor = _experimento_executor(raiz, logs, workers, consultas_por_cliente, rodadas)

    dados = RelatorioDados(
        ambiente={
            "python": sys.version.split()[0],
            "plataforma": platform.platform(),
            "cpus": os.cpu_count() or 0,
        },
        baseline=baseline,
        latencias=latencias,
        clientes=clientes_resultado,
        falhas=falhas,
        heterogeneo=heterogeneo,
        pool=pool,
        executor=executor,
    )
    graficos = gerar_graficos(
        [
            (item.latencia_ms, item.sequencial.media_ms, item.concorrente.media_ms)
            for item in latencias
        ],
        [(item.clientes, item.throughput_qps, item.throughput_ic95) for item in clientes_resultado],
        graficos_dir,
    )
    graficos += gerar_graficos_extras(
        (
            heterogeneo.sequencial.media_ms,
            heterogeneo.sequencial.ic95_ms,
            heterogeneo.concorrente.media_ms,
            heterogeneo.concorrente.ic95_ms,
            heterogeneo.soma_teorica_ms,
            heterogeneo.maximo_teorico_ms,
        ),
        [
            (item.max_workers, item.throughput_qps, item.throughput_ic95, item.teorico_qps)
            for item in executor
        ],
        [(_rotulo_curto(item.cenario), item.deteccao_ms, item.total_ms) for item in falhas],
        graficos_dir,
    )
    json_path = saida / "experimentos.json"
    json_path.write_text(
        json.dumps(asdict(dados), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    tabelas = _tabelas(dados)
    tabelas_path = saida / "tabelas.md"
    tabelas_path.write_text(tabelas + "\n", encoding="utf-8")
    relatorio_path = docs_dir / "experimentos.md"
    gerado_em = datetime.now(UTC).isoformat(timespec="seconds")
    prefixo_graficos = os.path.relpath(graficos_dir, docs_dir).replace(os.sep, "/")
    relatorio_path.write_text(
        _relatorio_markdown(dados, graficos, gerado_em, prefixo_graficos),
        encoding="utf-8",
    )
    maior_executor = max(executor, key=lambda item: item.max_workers)
    relatorio = RelatorioExperimentos(
        resumo=(
            f"Experimentos concluidos em {saida}.\n"
            f"- Baseline: sequencial {baseline.sequencial.media_ms:.2f} ms, "
            f"concorrente {baseline.concorrente.media_ms:.2f} ms\n"
            f"- Speedup maximo: {max(item.speedup for item in latencias):.2f}x "
            f"em {max(latencias, key=lambda item: item.speedup).latencia_ms:.0f} ms\n"
            f"- Vazao maxima: {max(item.throughput_qps for item in clientes_resultado):.1f} qps\n"
            f"- Latencias diferentes: speedup {heterogeneo.speedup:.2f}x "
            f"(teorico {heterogeneo.speedup_teorico:.2f}x)\n"
            f"- Executor com {maior_executor.max_workers} threads: "
            f"{maior_executor.throughput_qps:.1f} qps\n"
            f"- Relatorio: {relatorio_path}"
        ),
        json_path=json_path,
        tabelas_path=tabelas_path,
        relatorio_path=relatorio_path,
        graficos=graficos,
    )
    return relatorio
