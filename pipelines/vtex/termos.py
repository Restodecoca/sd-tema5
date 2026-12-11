"""Coleta dirigida: escolhe as paginas de produto pelo nome que aparece na URL.

Cada loja ordena o sitemap de um jeito; sem um criterio comum, as farmacias coletam
produtos diferentes e nao ha o que comparar.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Sequence
from pathlib import Path
from urllib.parse import urlsplit

from pipelines.vtex.normalizacao import tokens

Filtro = Callable[[str], bool]


def filtro_por_termos(termos: Sequence[str]) -> Filtro | None:
    """Aceita URLs cujo slug tem todas as palavras de algum termo; ``None`` sem termos."""
    grupos = [grupo for grupo in map(tokens, termos) if grupo]
    if not grupos:
        return None

    def aceita(url: str) -> bool:
        segmentos = [parte for parte in urlsplit(url).path.split("/") if parte]
        palavras = tokens(segmentos[0]) if segmentos else set[str]()
        return any(grupo <= palavras for grupo in grupos)

    return aceita


def ler_termos(arquivo: Path) -> list[str]:
    """Le um termo por linha, ignorando vazias e comentarios (``#``)."""
    linhas = (re.sub(r"#.*", "", linha).strip() for linha in arquivo.read_text().splitlines())
    return [linha for linha in linhas if linha]
