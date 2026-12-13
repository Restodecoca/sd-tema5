"""Gera os gráficos dos experimentos 1, 2, 4, 5 e 6 no formato dos slides da apresentação.

São versões dos gráficos do relatório feitas para a tela: sem título dentro da imagem
(o slide já tem um), rótulos direto nas linhas e barras, números com vírgula e as cores
do site. Lê ``resultados/trabalho2-remoto/experimentos.json`` e grava ``expN_slide.png``
na pasta indicada (padrão: ``resultados/trabalho2-remoto/slides``)::

    uv run python scripts/graficos_slides.py [pasta]
"""

from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure
from matplotlib.lines import Line2D

RESULTADOS = Path("resultados/trabalho2-remoto/experimentos.json")
SAIDA_PADRAO = Path("resultados/trabalho2-remoto/slides")

# Paleta do site (farmacompara).
AZUL = "#0083c3"
ROXO = "#662e8d"
PROFUNDO = "#3d1259"
LARANJA = "#e8692a"
TIJOLO = "#a8461c"
AMBAR = "#d98e1f"
FUNDO = "#faf8fb"
TEXTO = "#4f4f4f"
SUAVE = "#8a8094"
GRADE = "#e2dbe8"

plt.rcParams.update(
    {
        "font.family": "Noto Sans",
        "font.size": 14,
        "text.color": TEXTO,
        "axes.labelcolor": TEXTO,
        "xtick.color": TEXTO,
        "ytick.color": TEXTO,
        "axes.edgecolor": "#b9b0c2",
    }
)


def br(valor: float, casas: int = 0) -> str:
    """Formata um número no padrão brasileiro: ``1.234,5``."""
    return f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")


def _limpar(ax: Axes) -> None:
    ax.set_facecolor(FUNDO)
    for lado in ("top", "right"):
        ax.spines[lado].set_visible(False)


def figura(largura: float, altura: float) -> tuple[Figure, Axes]:
    """Figura com um eixo, fundo do site e sem as bordas de cima e da direita."""
    fig, ax = plt.subplots(figsize=(largura, altura), facecolor=FUNDO)
    _limpar(ax)
    return fig, ax


def salvar(fig: Figure, caminho: Path) -> None:
    """Grava em alta resolução, recortando a margem em volta."""
    fig.savefig(caminho, dpi=250, facecolor=FUNDO, bbox_inches="tight", pad_inches=0.12)
    plt.close(fig)


def marco(
    ax: Axes,
    x: float,
    texto: str,
    cor: str,
    topo: float,
    alinhamento: str = "left",
    folga: float | None = None,
    afastamento: float = 0.6,
) -> None:
    """Linha vertical tracejada com rótulo, que para logo acima do rótulo."""
    teto = ax.get_ylim()[1]
    folga = 0.05 * teto if folga is None else folga
    ax.axvline(x, ymax=(topo + folga) / teto, color=cor, linestyle="--", linewidth=1.8, zorder=2)
    deslocamento = afastamento if alinhamento == "left" else -afastamento
    ax.text(
        x + deslocamento,
        topo,
        texto,
        color=cor,
        fontsize=13,
        fontweight="bold",
        ha=alinhamento,
        va="top",
    )


def pontos(
    ax: Axes, buscas: list[dict[str, Any]], cores: dict[str, str], tamanho: float = 34
) -> None:
    """Uma bolinha por busca, colorida pela situação da Venancio."""
    for situacao, cor in cores.items():
        escolhidas = [
            b for b in buscas if b["servicos"] and b["servicos"]["venancio"]["situacao"] == situacao
        ]
        if escolhidas:
            ax.scatter(
                [b["t"] for b in escolhidas],
                [b["cliente_ms"] / 1000 for b in escolhidas],
                s=tamanho,
                color=cor,
                zorder=3,
                linewidths=0,
            )


def legenda_de_pontos(
    ax: Axes, rotulos: dict[str, str], cores: dict[str, str], posicao: float
) -> None:
    """Legenda em uma linha, abaixo do eixo."""
    alcas = [
        Line2D([], [], marker="o", linestyle="", markersize=9, color=cores[s], label=r)
        for s, r in rotulos.items()
    ]
    ax.legend(
        handles=alcas,
        loc="upper center",
        bbox_to_anchor=(0.5, posicao),
        ncol=len(alcas),
        frameon=False,
        fontsize=14,
        handletextpad=0.3,
        columnspacing=1.6,
    )


def experimento_1(d: dict[str, Any], saida: Path) -> None:
    """Barras com o tempo de cada farmácia, do backend e da soma em sequência."""
    r = d["exp1"]["resumo"]
    ps = r["por_servico"]
    barras = [
        ("Pague Menos", ps["paguemenos"]["media"], AZUL),
        ("Extrafarma", ps["extrafarma"]["media"], AZUL),
        ("Pacheco", ps["drogariaspacheco"]["media"], ROXO),
        ("Venancio", ps["venancio"]["media"], ROXO),
        ("Backend (paralelo)", r["backend"]["media"], PROFUNDO),
        ("Em sequência (soma)", r["soma_dos_servicos"]["media"], LARANJA),
    ]
    fig, ax = figura(7.2, 4.15)
    ys = [0, 1, 2, 3, 4.5, 5.5]
    ax.barh(ys, [b[1] for b in barras], color=[b[2] for b in barras], height=0.68, zorder=2)
    for y, (_, valor, cor) in zip(ys, barras, strict=True):
        ax.text(
            valor + 6,
            y,
            f"{br(valor, 1 if valor < 10 else 0)} ms",
            va="center",
            fontsize=15,
            fontweight="bold",
            color=cor,
        )
    ax.set_yticks(ys, [b[0] for b in barras], fontsize=15)
    ax.invert_yaxis()
    ax.set_xlim(0, 470)
    ax.set_xticks([0, 100, 200, 300, 400])
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0f} ms")
    ax.grid(True, axis="x", color=GRADE, linewidth=1, zorder=0)
    ax.spines["left"].set_visible(False)
    ax.tick_params(axis="y", length=0)
    alcas = [
        Line2D([], [], marker="s", linestyle="", markersize=12, color=c, label=t)
        for c, t in ((AZUL, "máquina 1 (Hostinger)"), (ROXO, "máquina 2 (Azure)"))
    ]
    ax.legend(
        handles=alcas,
        loc="upper right",
        bbox_to_anchor=(1.0, 1.02),
        frameon=False,
        fontsize=14,
        handletextpad=0.3,
    )
    salvar(fig, saida / "exp1_slide.png")


def experimento_2(d: dict[str, Any], saida: Path) -> None:
    """Tempo da busca pelo atraso, com uma farmácia lenta e com as quatro."""
    g = d["exp2"]["resumo"]
    atrasos = sorted({v["atraso_ms"] for v in g.values()})
    um = [g[f"um servico|{a:g}"]["cliente"]["media"] / 1000 for a in atrasos]
    todos = [g[f"todos os servicos|{a:g}"]["cliente"]["media"] / 1000 for a in atrasos]
    sequencia = [todos[0] + 4 * a / 1000 for a in atrasos]
    xs = [a / 1000 for a in atrasos]
    timeout = d["exp2"]["timeout_s"]

    fig, ax = figura(7.2, 4.15)
    ax.grid(True, axis="y", color=GRADE, linewidth=1, zorder=0)
    ax.axvspan(timeout, 2.75, color=LARANJA, alpha=0.10, linewidth=0, zorder=1)
    ax.axvline(timeout, color=LARANJA, linestyle="--", linewidth=1.8, zorder=2)
    ax.text(
        timeout + 0.07,
        3.7,
        f"timeout\n{br(timeout)} s",
        color=LARANJA,
        fontsize=13,
        fontweight="bold",
        va="top",
    )
    ax.text(timeout + 0.07, 2.15, "3 tentativas\ne desiste", color=PROFUNDO, fontsize=12, va="top")
    ax.text(
        xs[-1] + 0.07,
        um[-1],
        f"{br(um[-1], 1)} s",
        color=PROFUNDO,
        fontsize=14,
        fontweight="bold",
        va="center",
    )
    ax.plot(xs, sequencia, "--", color=SUAVE, linewidth=2, zorder=2)
    ax.text(
        1.2,
        7.3,
        "em sequência\n(soma dos atrasos)",
        color=SUAVE,
        fontsize=13,
        ha="right",
        va="center",
    )
    # "As quatro" vai por baixo e mais grossa: as duas curvas coincidem.
    ax.plot(xs, todos, color=LARANJA, linewidth=7, alpha=0.45, solid_capstyle="round", zorder=3)
    ax.plot(xs, um, color=PROFUNDO, linewidth=2.4, marker="o", markersize=7, zorder=4)
    ax.text(
        1.3,
        2.3,
        "uma farmácia lenta\nou as quatro",
        color=PROFUNDO,
        fontsize=12,
        ha="center",
        va="bottom",
    )
    ax.set_xlim(-0.05, 2.75)
    ax.set_ylim(0, 10.8)
    ax.set_xticks([0, 0.5, 1, 1.5, 2, 2.5], ["0 s", "0,5 s", "1 s", "1,5 s", "2 s", "2,5 s"])
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f} s")
    ax.set_xlabel("Atraso colocado em cada farmácia")
    ax.set_ylabel("Tempo da busca")
    salvar(fig, saida / "exp2_slide.png")


def experimento_4(d: dict[str, Any], saida: Path) -> None:
    """Linha do tempo do Circuit Breaker com a Venancio 6 s mais lenta."""
    cores = {"sucesso": AZUL, "timeout": LARANJA, "circuito_aberto": PROFUNDO}
    rotulos = {
        "sucesso": "Venancio respondeu",
        "timeout": "timeout",
        "circuito_aberto": "bloqueada pelo circuito",
    }
    e = d["exp4"]["execucoes"]["com circuit breaker"]
    fig, ax = figura(13.3, 3.3)
    ax.grid(True, axis="y", color=GRADE, linewidth=1)
    ax.set_ylim(0, 8.4)
    ax.axvspan(5, 40, color=LARANJA, alpha=0.10, zorder=1, linewidth=0)
    ax.text(5.6, 8.35, "Venancio 6 s mais lenta (5 s a 40 s)", color=TIJOLO, fontsize=13, va="top")
    pontos(ax, e["buscas"], cores)
    marco(ax, 16.7, "circuito abre\n16,7 s", LARANJA, 6.6)
    marco(ax, 31.8, "teste falha\n31,8 s", AMBAR, 6.6)
    marco(ax, 49.6, "circuito fecha\n49,6 s", AZUL, 6.6)
    ax.set_xlim(-1, 66)
    ax.set_ylabel("Tempo da busca (s)")
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0f} s")
    legenda_de_pontos(ax, rotulos, cores, -0.13)
    salvar(fig, saida / "exp4_slide.png")


def experimento_5(d: dict[str, Any], saida: Path) -> None:
    """Vazão e latência média por número de clientes simultâneos."""
    series = d["exp5"]["series"]
    normal, lento = series["servicos normais"], series["um servico lento (500 ms)"]
    clientes = [n["clientes"] for n in normal.values()]

    fig, (a1, a2) = plt.subplots(1, 2, figsize=(9.0, 3.9), facecolor=FUNDO)
    fig.subplots_adjust(wspace=0.32)
    for ax in (a1, a2):
        _limpar(ax)
        ax.grid(True, axis="y", color=GRADE, linewidth=1, zorder=0)
        ax.set_xticks(clientes, [str(c) for c in clientes])
        ax.set_xlim(0, 27)
        ax.set_xlabel("Clientes simultâneos")

    # Lei de Little: cada cliente espera a busca acabar, entao a vazao maxima e N / latencia.
    limite = [
        c / (n["latencia"]["media"] / 1000) for c, n in zip(clientes, normal.values(), strict=True)
    ]
    a1.plot(clientes, limite, "--", color=SUAVE, linewidth=1.8, zorder=2)
    a1.text(
        23.6,
        88,
        "limite: clientes ÷ latência",
        color=SUAVE,
        fontsize=13,
        ha="right",
        va="center",
    )
    for serie, cor in ((normal, AZUL), (lento, LARANJA)):
        niveis = list(serie.values())
        a1.plot(
            clientes,
            [n["vazao"] for n in niveis],
            color=cor,
            linewidth=2.6,
            marker="o",
            markersize=8,
            zorder=3,
        )
        a2.plot(
            clientes,
            [n["latencia"]["media"] for n in niveis],
            color=cor,
            linewidth=2.6,
            marker="o",
            markersize=8,
            zorder=3,
        )
        a1.text(
            25.6,
            serie["25"]["vazao"] - 4,
            br(serie["25"]["vazao"], 1),
            color=cor,
            fontsize=14,
            fontweight="bold",
            va="top",
            ha="center",
        )
        for c in ("1", "25"):
            media = serie[c]["latencia"]["media"]
            a2.text(
                int(c),
                media + 45,
                br(media),
                color=cor,
                fontsize=14,
                fontweight="bold",
                ha="center",
            )
    a1.set_ylim(0, 95)
    a1.set_title("Vazão (buscas/s)", loc="left", fontsize=15, fontweight="bold", color=PROFUNDO)
    a2.set_ylim(0, 1100)
    a2.set_yticks([0, 250, 500, 750, 1000])
    a2.yaxis.set_major_formatter(lambda v, _: br(v) + " ms")
    a2.set_title("Latência média", loc="left", fontsize=15, fontweight="bold", color=PROFUNDO)
    alcas = [
        Line2D([], [], color=c, marker="o", linewidth=2.6, markersize=8, label=t)
        for c, t in ((AZUL, "serviços normais"), (LARANJA, "Venancio 500 ms mais lenta"))
    ]
    fig.legend(
        handles=alcas,
        loc="lower center",
        bbox_to_anchor=(0.5, -0.17),
        ncol=2,
        frameon=False,
        fontsize=14,
    )
    salvar(fig, saida / "exp5_slide.png")


def experimento_6(d: dict[str, Any], saida: Path) -> None:
    """Linha do tempo da queda real do contêiner da Azure e da recuperação."""
    cores = {
        "sucesso": AZUL,
        "erro_http": TIJOLO,
        "erro_conexao": TIJOLO,
        "circuito_aberto": PROFUNDO,
    }
    rotulos = {
        "sucesso": "Venancio respondeu",
        "erro_http": "teste com o serviço fora",
        "circuito_aberto": "bloqueada pelo circuito",
    }
    e = d["exp6"]
    r = e["resumo"]
    fig, ax = figura(13.3, 3.3)
    ax.grid(True, axis="y", color=GRADE, linewidth=1)
    ax.set_ylim(0, 3.4)
    ax.axvspan(
        r["queda_em_s"], r["religado_em_s"], color=LARANJA, alpha=0.10, zorder=1, linewidth=0
    )
    ax.text(
        r["queda_em_s"] + 1,
        3.36,
        f"contêiner da Azure parado (Stop {br(r['queda_em_s'], 1)} s, "
        f"Start {br(r['religado_em_s'])} s)",
        color=TIJOLO,
        fontsize=13,
        va="top",
    )
    pontos(ax, e["buscas"], cores, tamanho=30)
    abriu, fechou = r["circuito_abriu_em_s"], r["circuito_fechou_em_s"]
    marco(ax, abriu, f"circuito abre\n{br(abriu, 1)} s", LARANJA, 2.75, folga=0.15, afastamento=0.8)
    marco(
        ax,
        fechou,
        f"circuito fecha\n{br(fechou, 1)} s",
        AZUL,
        2.75,
        "right",
        folga=0.15,
        afastamento=0.8,
    )
    teste = next(
        b
        for b in e["buscas"]
        if 40 < b["t"] < 55
        and b["servicos"]
        and b["servicos"]["venancio"]["situacao"] == "erro_http"
    )
    ax.annotate(
        "um teste a cada 15 s",
        xy=(teste["t"] - 0.3, teste["cliente_ms"] / 1000 + 0.08),
        xytext=(teste["t"] - 12, 1.65),
        fontsize=13,
        color=PROFUNDO,
        arrowprops={"arrowstyle": "->", "color": PROFUNDO, "linewidth": 1.4},
    )
    ax.set_xlim(-2, 133)
    ax.set_xticks(range(0, 131, 15))
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0f} s")
    ax.set_yticks([0, 1, 2, 3])
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f} s")
    ax.set_ylabel("Tempo da busca")
    legenda_de_pontos(ax, rotulos, cores, -0.13)
    salvar(fig, saida / "exp6_slide.png")


def main() -> None:
    """Gera os cinco gráficos na pasta pedida."""
    saida = Path(sys.argv[1]) if len(sys.argv) > 1 else SAIDA_PADRAO
    saida.mkdir(parents=True, exist_ok=True)
    d = json.loads(RESULTADOS.read_text("utf-8"))
    for gerar in (experimento_1, experimento_2, experimento_4, experimento_5, experimento_6):
        gerar(d, saida)
    print(f"gráficos em {saida}")


if __name__ == "__main__":
    main()
