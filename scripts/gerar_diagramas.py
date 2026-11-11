"""Gera o diagrama UML de casos de uso (notação padrão) em ``docs/diagramas``.

O Mermaid não possui diagrama de casos de uso; este script desenha atores,
fronteira do sistema, elipses, associações e relações ``<<include>>``/``<<extend>>``
com Matplotlib, de forma reproduzível: ``uv run python scripts/gerar_diagramas.py``.
"""

from __future__ import annotations

import math
import textwrap
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.patches import Ellipse, FancyArrowPatch, Rectangle

Ponto = tuple[float, float]

LARGURA_CASO = 3.3
ALTURA_CASO = 1.1
COR_LINHA = "#1F2A37"
COR_CASO = "#E8F1FB"
COR_FRONTEIRA = "#FBFCFE"

# Centros dos casos de uso (eixos em polegadas do desenho). As extensoes
# (UC03..UC06) chegam ao UC01 por direcoes distintas, sem cruzar outras elipses.
CASOS: dict[str, tuple[Ponto, str]] = {
    "UC01": ((9.6, 5.0), "Consultar preço de um produto"),
    "UC02": ((9.6, 7.6), "Comparar uma cesta de produtos"),
    "UC03": ((5.1, 3.9), "Consultar no modo sequencial"),
    "UC04": ((9.6, 2.3), "Consultar no modo concorrente"),
    "UC05": ((13.4, 3.2), "Tratar farmácia indisponível"),
    "UC06": ((14.2, 5.0), "Tratar farmácia lenta"),
    "UC07": ((5.1, 2.5), "Consultar estatísticas"),
    "UC08": ((5.1, 1.1), "Demonstrar o sistema"),
}

ATORES: dict[str, Ponto] = {
    "Usuário": (1.4, 5.5),
    "Apresentador /\nAdministrador": (1.4, 1.9),
    "Serviço de\nFarmácia": (17.9, 6.3),
}


def _ponto_na_elipse(centro: Ponto, alvo: Ponto) -> Ponto:
    """Ponto da borda da elipse de um caso de uso na direção do ``alvo``."""
    dx, dy = alvo[0] - centro[0], alvo[1] - centro[1]
    a, b = LARGURA_CASO / 2, ALTURA_CASO / 2
    fator = 1.0 / math.hypot(dx / a, dy / b)
    return centro[0] + dx * fator, centro[1] + dy * fator


def _ator(ax: Axes, nome: str, centro: Ponto, escala: float) -> None:
    x, y = centro
    ax.add_patch(Ellipse((x, y + 0.85), 0.42, 0.42, fill=False, ec=COR_LINHA, lw=1.8))
    ax.plot([x, x], [y + 0.64, y - 0.05], color=COR_LINHA, lw=1.8)
    ax.plot([x - 0.4, x + 0.4], [y + 0.45, y + 0.45], color=COR_LINHA, lw=1.8)
    ax.plot([x, x - 0.33], [y - 0.05, y - 0.65], color=COR_LINHA, lw=1.8)
    ax.plot([x, x + 0.33], [y - 0.05, y - 0.65], color=COR_LINHA, lw=1.8)
    ax.text(x, y - 0.95, nome, ha="center", va="top", fontsize=12 * escala, fontweight="bold")


def _caso(ax: Axes, codigo: str, centro: Ponto, titulo: str, escala: float) -> None:
    ax.add_patch(
        Ellipse(centro, LARGURA_CASO, ALTURA_CASO, fc=COR_CASO, ec=COR_LINHA, lw=1.6, zorder=2)
    )
    rotulo = "\n".join(textwrap.wrap(titulo, 21))
    ax.text(
        centro[0],
        centro[1],
        f"{codigo}\n{rotulo}",
        ha="center",
        va="center",
        fontsize=10.5 * escala,
        linespacing=1.25,
        zorder=3,
    )


def _associacao(ax: Axes, ator: Ponto, caso: str) -> None:
    centro = CASOS[caso][0]
    mao = (ator[0] + 0.4, ator[1] + 0.45)
    fim = _ponto_na_elipse(centro, mao)
    ax.plot([mao[0], fim[0]], [mao[1], fim[1]], color=COR_LINHA, lw=1.5, zorder=1)


def _associacao_secundaria(ax: Axes, ator: Ponto, caso: str) -> None:
    centro = CASOS[caso][0]
    mao = (ator[0] - 0.4, ator[1] + 0.45)
    fim = _ponto_na_elipse(centro, mao)
    ax.plot([mao[0], fim[0]], [mao[1], fim[1]], color=COR_LINHA, lw=1.5, zorder=1)


def _dependencia(ax: Axes, origem: str, destino: str, estereotipo: str, escala: float) -> None:
    """Seta tracejada ``origem -> destino`` rotulada com ``<<estereotipo>>``."""
    c1, c2 = CASOS[origem][0], CASOS[destino][0]
    p1, p2 = _ponto_na_elipse(c1, c2), _ponto_na_elipse(c2, c1)
    ax.add_patch(
        FancyArrowPatch(
            p1,
            p2,
            arrowstyle="->",
            mutation_scale=18,
            linestyle=(0, (5, 3)),
            color=COR_LINHA,
            lw=1.4,
            shrinkA=0,
            shrinkB=0,
            zorder=1,
        )
    )
    meio = ((p1[0] + p2[0]) / 2, (p1[1] + p2[1]) / 2)
    ax.text(
        meio[0],
        meio[1],
        f"«{estereotipo}»",
        ha="center",
        va="center",
        fontsize=9.5 * escala,
        style="italic",
        bbox={"fc": "white", "ec": "none", "pad": 1.5},
        zorder=4,
    )


def desenhar_casos_de_uso(destino: Path, escala_fonte: float = 1.0) -> None:
    """Desenha o diagrama de casos de uso e grava o PNG em ``destino``.

    ``escala_fonte`` amplia os textos (a variante dos slides usa fonte maior).
    """
    fig, ax = plt.subplots(figsize=(19.2, 10.6))
    ax.set_xlim(0, 19.2)
    ax.set_ylim(-0.4, 10.2)
    ax.set_aspect("equal")
    ax.axis("off")

    ax.add_patch(Rectangle((2.8, 0.3), 13.7, 9.7, fc=COR_FRONTEIRA, ec=COR_LINHA, lw=2.0, zorder=0))
    ax.text(
        9.65,
        9.6,
        "Agregador de Preços de Farmácias",
        ha="center",
        va="center",
        fontsize=14 * escala_fonte,
        fontweight="bold",
    )

    for nome, centro in ATORES.items():
        _ator(ax, nome, centro, escala_fonte)
    for codigo, (centro, titulo) in CASOS.items():
        _caso(ax, codigo, centro, titulo, escala_fonte)

    usuario = ATORES["Usuário"]
    for caso in ("UC01", "UC02"):
        _associacao(ax, usuario, caso)
    apresentador = ATORES["Apresentador /\nAdministrador"]
    for caso in ("UC07", "UC08"):
        _associacao(ax, apresentador, caso)
    for caso in ("UC01", "UC02"):
        _associacao_secundaria(ax, ATORES["Serviço de\nFarmácia"], caso)

    _dependencia(ax, "UC02", "UC01", "include", escala_fonte)
    for extensao in ("UC03", "UC04", "UC05", "UC06"):
        _dependencia(ax, extensao, "UC01", "extend", escala_fonte)

    ax.text(
        9.65,
        -0.15,
        "Atores à esquerda iniciam os casos de uso; o Serviço de Farmácia (ator secundário) "
        "é consultado nos UC01 e UC02.",
        ha="center",
        va="center",
        fontsize=9.5 * escala_fonte,
        color="#4B5563",
    )

    destino.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(destino, dpi=140, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    """Gera todos os diagramas desenhados por script."""
    raiz = Path(__file__).resolve().parent.parent
    destino = raiz / "docs" / "diagramas"
    desenhar_casos_de_uso(destino / "casos-de-uso.png")
    desenhar_casos_de_uso(destino / "casos-de-uso-slide.png", escala_fonte=1.25)


if __name__ == "__main__":
    main()
