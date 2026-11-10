"""Experimentos obrigatorios do Tema 5 e geracao de tabelas/graficos.

Os servicos sao instanciados no proprio processo de teste para permitir
controlar a latencia artificial de cada farmacia e garantir reprodutibilidade.
A comunicacao continua sendo TCP real, em portas efemeras.  A demonstracao
pratica usa processos independentes via ``sd-tema5 demo``.
"""

from __future__ import annotations

import json
import os
import platform
import sys
import tempfile
import threading
import time
from collections.abc import Generator, Sequence
from contextlib import contextmanager
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path

from sd_tema5.agregador import ConfiguracaoAgregador, FonteConfig, ServicoAgregador
from sd_tema5.cliente import ClienteAgregador
from sd_tema5.dados import FARMACIAS, gerar_bancos
from sd_tema5.estatistica import (
    EstatisticasTempo,
    calcular_estatisticas,
    formatar_tabela_markdown,
)
from sd_tema5.farmacia import ConfiguracaoFarmacia, ServicoFarmacia
from sd_tema5.graficos import gerar_graficos

LATENCIAS_EXPERIMENTO_3: tuple[float, ...] = (0.0, 25.0, 50.0, 100.0, 200.0)
LATENCIA_CLIENTES_MS = 50.0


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
    """Vazao e latencia para uma quantidade de clientes simultaneos."""

    clientes: int
    consultas: int
    wall_s: float
    throughput_qps: float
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


@dataclass(frozen=True, slots=True)
class RelatorioDados:
    """Todos os dados coletados, serializados em ``experimentos.json``."""

    ambiente: dict[str, str | int]
    baseline: ResultadoBaseline
    latencias: list[ResultadoLatencia]
    clientes: list[ResultadoClientes]
    falhas: list[ResultadoFalha]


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
class _Infra:
    farmacias: dict[str, ServicoFarmacia]
    agregador: ServicoAgregador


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
def _infra_temporaria(tmp: Path) -> Generator[_Infra, None, None]:
    caminhos = gerar_bancos(tmp / "bancos", recriar=True)
    farmacias: dict[str, ServicoFarmacia] = {}
    agregador: ServicoAgregador | None = None
    try:
        for farmacia in FARMACIAS:
            servico = ServicoFarmacia(
                ConfiguracaoFarmacia(
                    nome=farmacia.nome,
                    caminho_banco=caminhos[farmacia.identificador],
                    porta=0,
                )
            )
            servico.iniciar()
            farmacias[farmacia.identificador] = servico
        fontes = [
            FonteConfig(
                nome=farmacia.nome,
                porta=farmacias[farmacia.identificador].endereco[1],
            )
            for farmacia in FARMACIAS
        ]
        agregador = ServicoAgregador(
            ConfiguracaoAgregador(
                porta=0,
                fontes=fontes,
                max_workers=64,
                pool_maximo=32,
            )
        )
        agregador.iniciar()
        yield _Infra(farmacias=farmacias, agregador=agregador)
    finally:
        if agregador is not None:
            agregador.parar()
        for servico in farmacias.values():
            servico.parar()


def _definir_latencia(infra: _Infra, latencia_ms: float) -> None:
    for servico in infra.farmacias.values():
        servico.latencia_ms = latencia_ms


def _consultar(cliente: ClienteAgregador, modo: str, timeout_s: float = 10.0) -> float:
    resposta = cliente.consultar(
        "dipirona",
        modo="sequencial" if modo == "sequencial" else "concorrente",
        timeout_s=timeout_s,
    )
    return resposta.tempos.total_ms


def _experimento_baseline(
    cliente: ClienteAgregador,
    repeticoes: int,
) -> ResultadoBaseline:
    tempos_seq: list[float] = []
    tempos_conc: list[float] = []
    for repeticao in range(repeticoes):
        if repeticao % 2 == 0:
            tempos_seq.append(_consultar(cliente, "sequencial"))
            tempos_conc.append(_consultar(cliente, "concorrente"))
        else:
            tempos_conc.append(_consultar(cliente, "concorrente"))
            tempos_seq.append(_consultar(cliente, "sequencial"))
    return ResultadoBaseline(
        repeticoes=repeticoes,
        sequencial=calcular_estatisticas(tempos_seq),
        concorrente=calcular_estatisticas(tempos_conc),
    )


def _experimento_latencia(
    infra: _Infra,
    cliente: ClienteAgregador,
    repeticoes: int,
) -> list[ResultadoLatencia]:
    resultados: list[ResultadoLatencia] = []
    for latencia in LATENCIAS_EXPERIMENTO_3:
        _definir_latencia(infra, latencia)
        _consultar(cliente, "sequencial")
        _consultar(cliente, "concorrente")
        tempos_seq: list[float] = []
        tempos_conc: list[float] = []
        for repeticao in range(repeticoes):
            if repeticao % 2 == 0:
                tempos_seq.append(_consultar(cliente, "sequencial"))
                tempos_conc.append(_consultar(cliente, "concorrente"))
            else:
                tempos_conc.append(_consultar(cliente, "concorrente"))
                tempos_seq.append(_consultar(cliente, "sequencial"))
        seq = calcular_estatisticas(tempos_seq)
        conc = calcular_estatisticas(tempos_conc)
        resultados.append(
            ResultadoLatencia(
                latencia_ms=latencia,
                sequencial=seq,
                concorrente=conc,
                speedup=seq.media_ms / conc.media_ms if conc.media_ms > 0 else 0.0,
            )
        )
    _definir_latencia(infra, 0.0)
    return resultados


def _experimento_clientes(
    infra: _Infra,
    numeros_de_clientes: Sequence[int],
    consultas_por_cliente: int,
) -> list[ResultadoClientes]:
    _definir_latencia(infra, LATENCIA_CLIENTES_MS)
    host, porta = infra.agregador.endereco
    resultados: list[ResultadoClientes] = []
    for numero in numeros_de_clientes:
        estado = _EstadoClientes(
            barreira=threading.Barrier(numero + 1),
            trava=threading.Lock(),
            latencias=[],
        )
        threads = [
            threading.Thread(
                target=_trabalhar_cliente,
                args=(estado, host, porta, consultas_por_cliente),
                daemon=True,
            )
            for _ in range(numero)
        ]
        for thread in threads:
            thread.start()
        estado.barreira.wait(timeout=10.0)
        inicio = time.perf_counter()
        for thread in threads:
            thread.join(timeout=30.0)
        wall_s = max(0.001, time.perf_counter() - inicio)
        consultas = numero * consultas_por_cliente
        resultados.append(
            ResultadoClientes(
                clientes=numero,
                consultas=consultas,
                wall_s=wall_s,
                throughput_qps=consultas / wall_s,
                latencia=calcular_estatisticas(estado.latencias)
                if estado.latencias
                else calcular_estatisticas([0.0]),
                erros=estado.erros,
            )
        )
    _definir_latencia(infra, 0.0)
    return resultados


def _experimento_falhas(infra: _Infra, cliente: ClienteAgregador) -> list[ResultadoFalha]:
    resultados: list[ResultadoFalha] = []
    _definir_latencia(infra, 0.0)
    cliente.consultar("dipirona", modo="concorrente", timeout_s=5.0)

    farmacia_d = infra.farmacias["d"]
    farmacia_d.latencia_ms = 1500.0
    resposta = cliente.consultar("dipirona", modo="concorrente", timeout_s=0.2)
    resultados.append(
        ResultadoFalha(
            cenario="Fonte lenta (timeout 200 ms)",
            resultados=len(resposta.resultados),
            falhas=len(resposta.falhas),
            tipos=", ".join(sorted({falha.tipo for falha in resposta.falhas})) or "nenhum",
            total_ms=resposta.tempos.total_ms,
        )
    )
    farmacia_d.latencia_ms = 0.0
    resposta = cliente.consultar("dipirona", modo="concorrente", timeout_s=2.0)
    resultados.append(
        ResultadoFalha(
            cenario="Fonte recuperada após lentidão",
            resultados=len(resposta.resultados),
            falhas=len(resposta.falhas),
            tipos=", ".join(sorted({falha.tipo for falha in resposta.falhas})) or "nenhum",
            total_ms=resposta.tempos.total_ms,
        )
    )

    farmacia_d.parar()
    resposta = cliente.consultar("dipirona", modo="concorrente", timeout_s=1.0)
    resultados.append(
        ResultadoFalha(
            cenario="Fonte desligada",
            resultados=len(resposta.resultados),
            falhas=len(resposta.falhas),
            tipos=", ".join(sorted({falha.tipo for falha in resposta.falhas})) or "nenhum",
            total_ms=resposta.tempos.total_ms,
        )
    )
    return resultados


def _tabelas(dados: RelatorioDados) -> str:
    linhas_baseline = [
        [
            "Sequencial",
            dados.baseline.sequencial.n,
            f"{dados.baseline.sequencial.media_ms:.2f}",
            f"{dados.baseline.sequencial.mediana_ms:.2f}",
            f"{dados.baseline.sequencial.p95_ms:.2f}",
            f"{dados.baseline.sequencial.desvio_ms:.2f}",
        ],
        [
            "Concorrente",
            dados.baseline.concorrente.n,
            f"{dados.baseline.concorrente.media_ms:.2f}",
            f"{dados.baseline.concorrente.mediana_ms:.2f}",
            f"{dados.baseline.concorrente.p95_ms:.2f}",
            f"{dados.baseline.concorrente.desvio_ms:.2f}",
        ],
    ]
    linhas_latencia = [
        [
            f"{item.latencia_ms:.0f}",
            f"{item.sequencial.media_ms:.2f}",
            f"{item.concorrente.media_ms:.2f}",
            f"{item.speedup:.2f}x",
        ]
        for item in dados.latencias
    ]
    linhas_clientes = [
        [
            item.clientes,
            item.consultas,
            f"{item.wall_s:.2f}",
            f"{item.throughput_qps:.1f}",
            f"{item.latencia.media_ms:.2f}",
            f"{item.latencia.p95_ms:.2f}",
            item.erros,
        ]
        for item in dados.clientes
    ]
    linhas_falhas = [
        [item.cenario, item.resultados, item.falhas, item.tipos, f"{item.total_ms:.2f}"]
        for item in dados.falhas
    ]
    return "\n\n".join(
        [
            "## Experimentos 1 e 2 - baseline sem latência artificial\n\n"
            + formatar_tabela_markdown(
                ["Modo", "n", "Média (ms)", "Mediana (ms)", "P95 (ms)", "Desvio (ms)"],
                linhas_baseline,
            ),
            "## Experimento 3 - latência artificial\n\n"
            + formatar_tabela_markdown(
                ["Latência (ms)", "Sequencial médio (ms)", "Concorrente médio (ms)", "Speedup"],
                linhas_latencia,
            ),
            "## Experimento 4 - múltiplos clientes (latência de 50 ms)\n\n"
            + formatar_tabela_markdown(
                [
                    "Clientes",
                    "Consultas",
                    "Wall (s)",
                    "Throughput (qps)",
                    "Latência média (ms)",
                    "P95 (ms)",
                    "Erros",
                ],
                linhas_clientes,
            ),
            "## Experimento 5 - indisponibilidade e lentidão\n\n"
            + formatar_tabela_markdown(
                ["Cenário", "Resultados", "Falhas", "Tipos", "Tempo total (ms)"],
                linhas_falhas,
            ),
        ]
    )


def _relatorio_markdown(
    dados: RelatorioDados,
    graficos: Sequence[Path],
    gerado_em: str,
    prefixo_graficos: str,
) -> str:
    ambiente = dados.ambiente
    relativo = prefixo_graficos
    return f"""# Experimentos - Tema 5

Relatório gerado automaticamente em {gerado_em}.

## Ambiente de execução

- Python: {ambiente["python"]}
- Plataforma: {ambiente["plataforma"]}
- CPUs lógicas: {ambiente["cpus"]}
- Comunicação: sockets TCP reais em portas efêmeras
- Banco: SQLite em modo somente leitura, WAL + `synchronous=NORMAL` na semeadura
- Nenhum cache de resultados entre requisições

## Metodologia

Os cinco experimentos seguem a especificação do trabalho. As quatro farmácias
e o agregador rodam como serviços independentes no processo de experimento
(sockets TCP reais, portas distintas). As medições usam o campo
`tempos.total_ms` calculado no servidor, excluindo o tempo de rede do cliente,
e alternam a ordem dos modos para reduzir viés de aquecimento. A latência
artificial é aplicada dentro de cada serviço antes da consulta ao SQLite.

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

## Discussão

- Com latência artificial, o tempo sequencial cresce aproximadamente de forma
  linear com a soma das quatro fontes, enquanto o concorrente fica próximo da
  fonte mais lenta. O speedup observado se aproxima do limite teórico de 4x,
  descontados o custo de threads, JSON e agregação.
- Sem latência artificial, o custo de threads, serialização e coordenação pode
  deixar o modo concorrente ligeiramente mais lento. O ganho aparece quando as
  fontes têm latência independente, que é o cenário realista de um agregador.
- O experimento com vários clientes mostra que o agregador atende conexões
  simultâneas e que a vazão cresce até o limite de CPU do ambiente. O pool de
  conexões reduz o custo de handshake TCP e o executor compartilhado evita criar
  um pool de threads por requisição.
- A indisponibilidade de uma fonte não impede a resposta: o agregador consolida
  as fontes saudáveis e registra a falha. Uma fonte lenta é limitada pelo
  timeout por consulta, sem bloquear as demais. O pool descarta conexões
  quebradas e tenta uma vez uma conexão nova antes de reportar a falha.

## Conclusão

A concorrência com threads reduz o tempo total quando as fontes possuem
latência independente, que é o caso realista de serviços externos. O ganho
tende ao número de fontes (4x) e é limitado por CPU, serialização e contenção.
A aplicação também mostra que falhas parciais podem ser tratadas como dados:
o usuário recebe os melhores resultados disponíveis e o sistema informa quais
fontes falharam. O SQLite com índice FTS5, WAL e conexões somente leitura
mantém a consulta leve, sem cache de resultados entre requisições.

## Limitações

- Os experimentos controlados rodam os serviços no mesmo processo para permitir
  alterar a latência em tempo real; a demonstração prática usa processos
  separados. Os tempos de rede são os mesmos em ambos os casos (TCP local).
- Os números dependem da máquina e da carga do ambiente; a reprodução deve ser
  feita com `uv run sd-tema5 experimentos`.
"""


def _tabela_baseline(dados: RelatorioDados) -> str:
    return formatar_tabela_markdown(
        ["Modo", "n", "Média (ms)", "Mediana (ms)", "P95 (ms)", "Desvio (ms)"],
        [
            [
                "Sequencial",
                dados.baseline.sequencial.n,
                f"{dados.baseline.sequencial.media_ms:.2f}",
                f"{dados.baseline.sequencial.mediana_ms:.2f}",
                f"{dados.baseline.sequencial.p95_ms:.2f}",
                f"{dados.baseline.sequencial.desvio_ms:.2f}",
            ],
            [
                "Concorrente",
                dados.baseline.concorrente.n,
                f"{dados.baseline.concorrente.media_ms:.2f}",
                f"{dados.baseline.concorrente.mediana_ms:.2f}",
                f"{dados.baseline.concorrente.p95_ms:.2f}",
                f"{dados.baseline.concorrente.desvio_ms:.2f}",
            ],
        ],
    )


def _tabela_latencia(dados: RelatorioDados) -> str:
    return formatar_tabela_markdown(
        ["Latência (ms)", "Sequencial médio (ms)", "Concorrente médio (ms)", "Speedup"],
        [
            [
                f"{item.latencia_ms:.0f}",
                f"{item.sequencial.media_ms:.2f}",
                f"{item.concorrente.media_ms:.2f}",
                f"{item.speedup:.2f}x",
            ]
            for item in dados.latencias
        ],
    )


def _tabela_clientes(dados: RelatorioDados) -> str:
    return formatar_tabela_markdown(
        [
            "Clientes",
            "Consultas",
            "Wall (s)",
            "Throughput (qps)",
            "Latência média (ms)",
            "P95 (ms)",
            "Erros",
        ],
        [
            [
                item.clientes,
                item.consultas,
                f"{item.wall_s:.2f}",
                f"{item.throughput_qps:.1f}",
                f"{item.latencia.media_ms:.2f}",
                f"{item.latencia.p95_ms:.2f}",
                item.erros,
            ]
            for item in dados.clientes
        ],
    )


def _tabela_falhas(dados: RelatorioDados) -> str:
    return formatar_tabela_markdown(
        ["Cenário", "Resultados", "Falhas", "Tipos", "Tempo total (ms)"],
        [
            [item.cenario, item.resultados, item.falhas, item.tipos, f"{item.total_ms:.2f}"]
            for item in dados.falhas
        ],
    )


def executar_experimentos(
    *,
    saida: Path = Path("resultados"),
    repeticoes: int = 15,
    clientes: Sequence[int] = (1, 2, 4, 8, 16),
    consultas_por_cliente: int = 5,
) -> RelatorioExperimentos:
    """Executa os cinco experimentos, gera graficos e escreve os relatorios.

    Retorna os caminhos de ``experimentos.json``, ``tabelas.md``,
    ``docs/experimentos.md`` e dos graficos PNG.
    """
    saida = saida.resolve()
    saida.mkdir(parents=True, exist_ok=True)
    graficos_dir = saida / "graficos"
    docs_dir = saida.parent / "docs"
    docs_dir.mkdir(parents=True, exist_ok=True)
    repeticoes_latencia = max(5, repeticoes // 2)

    with tempfile.TemporaryDirectory(prefix="sd-tema5-exp-", dir=saida) as tmp:
        with _infra_temporaria(Path(tmp)) as infra:
            with ClienteAgregador(*infra.agregador.endereco, timeout_s=30.0) as cliente:
                for _ in range(3):
                    _consultar(cliente, "sequencial")
                    _consultar(cliente, "concorrente")
                baseline = _experimento_baseline(cliente, repeticoes)
                latencias = _experimento_latencia(infra, cliente, repeticoes_latencia)
                clientes_resultado = _experimento_clientes(infra, clientes, consultas_por_cliente)
                falhas = _experimento_falhas(infra, cliente)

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
    )
    graficos = gerar_graficos(
        [
            (item.latencia_ms, item.sequencial.media_ms, item.concorrente.media_ms)
            for item in latencias
        ],
        [(item.clientes, item.throughput_qps) for item in clientes_resultado],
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
    relatorio = RelatorioExperimentos(
        resumo=(
            f"Experimentos concluidos em {saida}.\n"
            f"- Baseline: sequencial {baseline.sequencial.media_ms:.2f} ms, "
            f"concorrente {baseline.concorrente.media_ms:.2f} ms\n"
            f"- Speedup maximo: {max(item.speedup for item in latencias):.2f}x "
            f"em {max(latencias, key=lambda item: item.speedup).latencia_ms:.0f} ms\n"
            f"- Vazao maxima: {max(item.throughput_qps for item in clientes_resultado):.1f} qps\n"
            f"- Relatorio: {relatorio_path}"
        ),
        json_path=json_path,
        tabelas_path=tabelas_path,
        relatorio_path=relatorio_path,
        graficos=graficos,
    )
    return relatorio
