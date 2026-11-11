"""Estatistica descritiva e tabelas Markdown dos experimentos."""

from __future__ import annotations

import math
import statistics
from collections.abc import Sequence
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class EstatisticasTempo:
    """Resumo estatistico de uma amostra de tempos em milissegundos."""

    n: int
    media_ms: float
    mediana_ms: float
    desvio_ms: float
    p95_ms: float
    minimo_ms: float
    maximo_ms: float
    ic95_ms: float = 0.0
    """Meia-largura do intervalo de confianca de 95% da media."""


# Valores criticos de t de Student (bicaudal, 95%) para 1..30 graus de liberdade.
_T_95: tuple[float, ...] = (
    12.706, 4.303, 3.182, 2.776, 2.571, 2.447, 2.365, 2.306, 2.262, 2.228,
    2.201, 2.179, 2.160, 2.145, 2.131, 2.120, 2.110, 2.101, 2.093, 2.086,
    2.080, 2.074, 2.069, 2.064, 2.060, 2.056, 2.052, 2.048, 2.045, 2.042,
)  # fmt: skip


def meia_largura_ic95(desvio: float, n: int) -> float:
    """Meia-largura do IC de 95% da media: ``t * desvio / sqrt(n)``.

    Usa a distribuicao t de Student, adequada as amostras pequenas dos
    experimentos; acima de 30 graus de liberdade aproxima por 1,96.
    """
    if n < 2:
        return 0.0
    graus = n - 1
    critico = _T_95[graus - 1] if graus <= len(_T_95) else 1.96
    return critico * desvio / math.sqrt(n)


def calcular_estatisticas(valores: Sequence[float]) -> EstatisticasTempo:
    """Calcula media, mediana, desvio, P95, minimo, maximo e IC95 da media.

    O P95 usa o posto mais proximo (nearest rank), adequado a amostras pequenas
    de experimentos. Levanta ``ValueError`` para amostra vazia.
    """
    if not valores:
        raise ValueError("nao e possivel calcular estatisticas sem amostras")
    ordenados = sorted(valores)
    n = len(ordenados)
    indice_p95 = min(n - 1, math.ceil(0.95 * n) - 1)
    desvio = statistics.stdev(ordenados) if n > 1 else 0.0
    return EstatisticasTempo(
        n=n,
        media_ms=sum(ordenados) / n,
        mediana_ms=statistics.median(ordenados),
        desvio_ms=desvio,
        p95_ms=ordenados[indice_p95],
        minimo_ms=ordenados[0],
        maximo_ms=ordenados[-1],
        ic95_ms=meia_largura_ic95(desvio, n),
    )


def formatar_tabela_markdown(
    cabecalhos: Sequence[str],
    linhas: Sequence[Sequence[object]],
) -> str:
    """Renderiza uma tabela Markdown simples com cabecalho e separador."""
    texto = [
        "| " + " | ".join(cabecalhos) + " |",
        "| " + " | ".join("---" for _ in cabecalhos) + " |",
    ]
    for linha in linhas:
        texto.append("| " + " | ".join(str(valor) for valor in linha) + " |")
    return "\n".join(texto)
