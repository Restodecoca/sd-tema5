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


def calcular_estatisticas(valores: Sequence[float]) -> EstatisticasTempo:
    """Calcula media, mediana, desvio, P95, minimo e maximo.

    O P95 usa o posto mais proximo (nearest rank), adequado a amostras pequenas
    de experimentos. Levanta ``ValueError`` para amostra vazia.
    """
    if not valores:
        raise ValueError("nao e possivel calcular estatisticas sem amostras")
    ordenados = sorted(valores)
    n = len(ordenados)
    indice_p95 = min(n - 1, math.ceil(0.95 * n) - 1)
    return EstatisticasTempo(
        n=n,
        media_ms=sum(ordenados) / n,
        mediana_ms=statistics.median(ordenados),
        desvio_ms=statistics.stdev(ordenados) if n > 1 else 0.0,
        p95_ms=ordenados[indice_p95],
        minimo_ms=ordenados[0],
        maximo_ms=ordenados[-1],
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
