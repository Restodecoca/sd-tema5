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
from matplotlib.patches import Ellipse, FancyArrowPatch, FancyBboxPatch, Rectangle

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


def _dependencia(
    ax: Axes,
    origem: str,
    destino: str,
    estereotipo: str,
    escala: float,
    casos: dict[str, tuple[Ponto, str]] = CASOS,
) -> None:
    """Seta tracejada ``origem -> destino`` rotulada com ``<<estereotipo>>``."""
    c1, c2 = casos[origem][0], casos[destino][0]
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


# Trabalho 2: mesma notacao, com os casos de uso da aplicacao Web distribuida.
CASOS_T2: dict[str, tuple[Ponto, str]] = {
    "UC01": ((8.2, 7.5), "Comparar preços de um produto"),
    "UC02": ((8.2, 9.2), "Ver aviso de resultado parcial"),
    "UC03": ((6.0, 5.4), "Acompanhar situação dos serviços"),
    "UC04": ((6.0, 3.4), "Consultar registro de falhas"),
    "UC05": ((9.6, 1.9), "Simular falha e recuperação"),
    "UC06": ((13.6, 1.3), "Coletar preços periodicamente"),
    "UC07": ((12.8, 6.0), "Tratar serviço lento ou indisponível"),
    "UC08": ((12.8, 3.9), "Suspender chamadas (Circuit Breaker)"),
}

ATORES_T2: dict[str, Ponto] = {
    "Usuário": (1.4, 7.0),
    "Operador /\nApresentador": (1.4, 2.8),
    "Serviço de\nFarmácia": (17.9, 7.6),
    "Site da\nfarmácia": (17.9, 1.6),
}


def desenhar_casos_de_uso_t2(destino: Path) -> None:
    """Desenha o diagrama de casos de uso do Trabalho 2 e grava o PNG em ``destino``."""
    fig, ax = plt.subplots(figsize=(19.2, 11.2))
    ax.set_xlim(0, 19.2)
    ax.set_ylim(0, 11.0)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.add_patch(
        Rectangle((2.8, 0.3), 13.7, 10.4, fc=COR_FRONTEIRA, ec=COR_LINHA, lw=2.0, zorder=0)
    )
    ax.text(
        9.65,
        10.3,
        "Comparador de Preços de Farmácias (Web)",
        ha="center",
        va="center",
        fontsize=14,
        fontweight="bold",
    )
    for nome, centro in ATORES_T2.items():
        _ator(ax, nome, centro, 1.0)
    for codigo, (centro, titulo) in CASOS_T2.items():
        _caso(ax, codigo, centro, titulo, 1.0)
    ligacoes = {
        "Usuário": ("UC01", "UC03"),
        "Operador /\nApresentador": ("UC03", "UC04", "UC05"),
        "Serviço de\nFarmácia": ("UC01",),
        "Site da\nfarmácia": ("UC06",),
    }
    for nome, casos in ligacoes.items():
        x, y = ATORES_T2[nome]
        mao = (x + 0.4 if x < 9 else x - 0.4, y + 0.45)
        for caso in casos:
            fim = _ponto_na_elipse(CASOS_T2[caso][0], mao)
            ax.plot([mao[0], fim[0]], [mao[1], fim[1]], color=COR_LINHA, lw=1.5, zorder=1)
    for origem, alvo in (("UC02", "UC01"), ("UC07", "UC01"), ("UC08", "UC07")):
        _dependencia(ax, origem, alvo, "extend", 1.0, CASOS_T2)
    destino.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(destino, dpi=140, bbox_inches="tight", facecolor="white")
    plt.close(fig)


# --- Trabalho 2: arquitetura nos dois servidores ---------------------------------------------
CORES_T2 = {
    "web": "#DBEAFE",
    "backend": "#FDE68A",
    "servico": "#D1FAE5",
    "dados": "#E5E7EB",
    "externo": "#F3E8FF",
}


def _bloco(ax: Axes, area: tuple[float, float, float, float], texto: str, cor: str) -> None:
    """Caixa ``(x, y, largura, altura)`` com o titulo em negrito na primeira linha."""
    x, y, largura, altura = area
    ax.add_patch(
        FancyBboxPatch(
            (x, y),
            largura,
            altura,
            boxstyle="round,pad=0,rounding_size=0.18",
            fc=cor,
            ec=COR_LINHA,
            lw=1.6,
            zorder=2,
        )
    )
    titulo, _, resto = texto.partition("\n")
    meio_x, meio_y = x + largura / 2, y + altura / 2
    deslocamento = 0.2 * resto.count("\n") + 0.22 if resto else 0.0
    ax.text(
        meio_x,
        meio_y + deslocamento,
        titulo,
        ha="center",
        va="center",
        fontsize=14,
        fontweight="bold",
        zorder=3,
    )
    if resto:
        ax.text(
            meio_x,
            meio_y - 0.22,
            resto,
            ha="center",
            va="center",
            fontsize=11.5,
            linespacing=1.3,
            zorder=3,
        )


def _seta(ax: Axes, inicio: Ponto, fim: Ponto, *, tracejada: bool = False) -> None:
    ax.add_patch(
        FancyArrowPatch(
            inicio,
            fim,
            arrowstyle="-|>",
            mutation_scale=18,
            color=COR_LINHA,
            lw=1.7,
            linestyle=(0, (5, 3)) if tracejada else "-",
            shrinkA=0,
            shrinkB=0,
            zorder=1,
        )
    )


def _rotulo(ax: Axes, centro: Ponto, texto: str) -> None:
    ax.text(
        *centro,
        texto,
        ha="center",
        va="center",
        fontsize=11,
        style="italic",
        linespacing=1.25,
        bbox={"fc": "white", "ec": "none", "pad": 2.0},
        zorder=4,
    )


def desenhar_arquitetura_t2(destino: Path) -> None:
    """Desenha os dois servidores e suas ligacoes (formato 16:9, para os slides)."""
    fig, ax = plt.subplots(figsize=(19.2, 10.8))
    ax.set_xlim(0, 19.2)
    ax.set_ylim(0, 10.8)
    ax.set_aspect("equal")
    ax.axis("off")

    for x, largura, titulo, subtitulo in (
        (3.0, 8.2, "Servidor 1 — VPS Hostinger", "agregador.blipe.cloud"),
        (13.2, 5.8, "Servidor 2 — VM Azure", "pacheco.blipe.cloud · venancio.blipe.cloud"),
    ):
        ax.add_patch(
            Rectangle((x, 1.7), largura, 8.9, fc=COR_FRONTEIRA, ec=COR_LINHA, lw=2.2, zorder=0)
        )
        ax.text(
            x + largura / 2, 10.25, titulo, ha="center", va="center", fontsize=16, fontweight="bold"
        )
        ax.text(
            x + largura / 2, 9.82, subtitulo, ha="center", va="center", fontsize=12, color="#4B5563"
        )

    _bloco(ax, (0.15, 7.1, 2.0, 1.5), "Navegador\nusuário", CORES_T2["externo"])
    _bloco(ax, (3.4, 7.1, 2.4, 1.5), "Frontend\nReact + nginx", CORES_T2["web"])
    _bloco(
        ax,
        (7.0, 6.8, 3.9, 2.1),
        "Backend (FastAPI)\ntimeout · retry\nCircuit Breaker",
        CORES_T2["backend"],
    )
    _bloco(ax, (3.4, 4.7, 3.0, 1.2), "Pague Menos\nserviço :9200", CORES_T2["servico"])
    _bloco(ax, (7.8, 4.7, 3.0, 1.2), "Extrafarma\nserviço :9201", CORES_T2["servico"])
    _bloco(
        ax,
        (3.4, 2.2, 7.4, 1.2),
        "PostgreSQL + Redis\npreços, registro de falhas e cache",
        CORES_T2["dados"],
    )
    _bloco(ax, (13.5, 4.7, 2.5, 1.3), "Pacheco\nserviço :9202", CORES_T2["servico"])
    _bloco(ax, (16.4, 4.7, 2.5 - 0.1, 1.3), "Venancio\nserviço :9203", CORES_T2["servico"])
    _bloco(ax, (13.5, 2.2, 5.3, 1.2), "PostgreSQL + Redis\npreços e cache", CORES_T2["dados"])
    _bloco(
        ax,
        (3.0, 0.15, 16.0, 0.75),
        "Sites das farmácias: Pague Menos · Extrafarma · Drogarias Pacheco · Venancio",
        CORES_T2["externo"],
    )

    _seta(ax, (2.15, 7.85), (3.4, 7.85))
    _rotulo(ax, (2.6, 8.25), "HTTPS")
    _seta(ax, (5.8, 7.85), (7.0, 7.85))
    _rotulo(ax, (6.4, 8.2), "/api")
    _seta(ax, (7.7, 6.8), (5.5, 5.9))
    _seta(ax, (9.4, 6.8), (9.4, 5.9))
    _rotulo(ax, (9.4, 6.35), "REST/JSON")
    _seta(ax, (10.9, 7.4), (14.7, 6.0))
    _seta(ax, (10.9, 8.3), (17.6, 6.0))
    _rotulo(ax, (12.2, 6.1), "REST/JSON\nHTTPS pela\ninternet")
    _seta(ax, (7.1, 6.8), (7.1, 3.4), tracejada=True)
    _rotulo(ax, (7.1, 4.05), "registro\nde falhas")

    for x in (4.9, 9.3, 14.75, 17.6):
        _seta(ax, (x, 4.7), (x, 3.4))

    _seta(ax, (11.2, 9.25), (13.2, 9.25), tracejada=True)
    _rotulo(ax, (12.2, 9.8), "Dokploy\n(deploy por SSH)")
    for x in (7.1, 16.1):
        _seta(ax, (x, 1.7), (x, 0.9), tracejada=True)
        _rotulo(ax, (x, 1.3), "coleta periódica de preços")

    destino.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(destino, dpi=140, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def desenhar_componentes_t2(destino: Path) -> None:
    """Desenha os componentes da aplicacao e quem chama quem."""
    fig, ax = plt.subplots(figsize=(13, 7.6))
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 7.6)
    ax.set_aspect("equal")
    ax.axis("off")
    _bloco(ax, (0.1, 3.4, 1.9, 1.0), "Navegador", CORES_T2["externo"])
    _bloco(ax, (2.8, 3.3, 2.2, 1.2), "Frontend\nReact + nginx", CORES_T2["web"])
    _bloco(ax, (5.9, 3.3, 2.2, 1.2), "Backend\nFastAPI", CORES_T2["backend"])
    _bloco(ax, (5.9, 0.4, 2.2, 1.1), "PostgreSQL\nregistro", CORES_T2["dados"])
    nomes = (
        ("Pague Menos", 9200),
        ("Extrafarma", 9201),
        ("Drogarias Pacheco", 9202),
        ("Venancio", 9203),
    )
    for i, (nome, porta) in enumerate(nomes):
        y = 6.0 - i * 1.75
        _bloco(ax, (9.6, y, 3.3, 1.2), f"{nome}\nserviço :{porta}", CORES_T2["servico"])
        _seta(ax, (8.1, 3.9), (9.6, y + 0.6))
    _seta(ax, (2.0, 3.9), (2.8, 3.9))
    _seta(ax, (5.0, 3.9), (5.9, 3.9))
    _rotulo(ax, (2.4, 4.25), "HTTPS")
    _rotulo(ax, (5.45, 4.25), "/api")
    _rotulo(ax, (8.55, 5.35), "REST/JSON")
    _seta(ax, (7.0, 3.3), (7.0, 1.5), tracejada=True)
    destino.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(destino, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def desenhar_sequencia_t2(destino: Path) -> None:
    """Desenha a busca com uma farmacia sem responder (diagrama de sequencia)."""
    fig, ax = plt.subplots(figsize=(13, 12))
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 12)
    ax.axis("off")
    x = {"U": 0.8, "F": 2.9, "B": 5.2, "S": 8.0, "V": 10.4, "R": 12.2}
    nomes = {
        "U": "Usuário",
        "F": "Frontend",
        "B": "Backend",
        "S": "Três farmácias\nsaudáveis",
        "V": "Venancio\n(sem responder)",
        "R": "Registro",
    }
    for chave, cx in x.items():
        largura = 2.1 if chave in "SV" else 1.5
        ax.add_patch(
            Rectangle((cx - largura / 2, 11.05), largura, 0.8, fc=COR_CASO, ec=COR_LINHA, lw=1.5)
        )
        ax.text(cx, 11.45, nomes[chave], ha="center", va="center", fontsize=12, fontweight="bold")
        ax.plot([cx, cx], [0.3, 11.05], color="#9CA3AF", lw=1, linestyle=(0, (4, 4)), zorder=0)

    def mensagem(de: str, para: str, y: float, texto: str, *, volta: bool = False) -> None:
        _seta(ax, (x[de], y), (x[para], y), tracejada=volta)
        ax.text(
            (x[de] + x[para]) / 2,
            y + 0.16,
            texto,
            ha="center",
            va="bottom",
            fontsize=11,
            zorder=4,
            bbox={"fc": "white", "ec": "none", "pad": 1.0},
        )

    def nota(y: float, texto: str) -> None:
        ax.text(
            (x["B"] + x["V"]) / 2,
            y,
            texto,
            ha="center",
            va="center",
            fontsize=11,
            zorder=4,
            bbox={"fc": "#FEF3C7", "ec": "#B45309", "pad": 4.0},
        )

    mensagem("U", "F", 10.4, "pesquisa “dorflex”")
    mensagem("F", "B", 9.6, "GET /api/busca")
    ax.add_patch(Rectangle((4.4, 3.45), 6.9, 5.6, fill=False, ec=COR_LINHA, lw=1.1))
    ax.text(4.5, 8.8, "par: consultas em paralelo", fontsize=11, fontweight="bold", va="center")
    mensagem("B", "S", 8.1, "GET /api/produtos")
    mensagem("S", "B", 7.4, "200 com os produtos", volta=True)
    mensagem("B", "V", 6.6, "tentativa 1")
    nota(6.15, "timeout de 2 s")
    mensagem("B", "V", 5.4, "tentativa 2, após 0,2 s")
    nota(4.95, "timeout de 2 s")
    mensagem("B", "V", 4.2, "tentativa 3, após 0,4 s")
    nota(3.75, "timeout de 2 s")
    mensagem("B", "R", 2.8, "registra cada consulta e suas tentativas")
    ax.text(
        x["B"] + 0.15,
        2.15,
        "agrupa por GTIN e ordena",
        fontsize=11,
        va="center",
        bbox={"fc": "white", "ec": COR_LINHA, "pad": 3.0},
        zorder=4,
    )
    mensagem("B", "F", 1.35, "200 “parcial” + produtos", volta=True)
    mensagem("F", "U", 0.6, "preços e aviso", volta=True)
    destino.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(destino, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def desenhar_circuit_breaker_t2(destino: Path) -> None:
    """Desenha os tres estados do Circuit Breaker e as transicoes."""
    fig, ax = plt.subplots(figsize=(13, 6.4))
    ax.set_xlim(0, 13)
    ax.set_ylim(0, 6.4)
    ax.set_aspect("equal")
    ax.axis("off")
    _bloco(ax, (0.6, 3.9, 3.2, 1.5), "Fechado\nchamadas normais", "#DCFCE7")
    _bloco(ax, (9.2, 3.9, 3.2, 1.5), "Aberto\no serviço não é chamado", "#FEE2E2")
    _bloco(ax, (4.9, 0.4, 3.2, 1.5), "Meio aberto\numa chamada de teste", "#FEF3C7")
    _seta(ax, (3.8, 4.65), (9.2, 4.65))
    _rotulo(ax, (6.5, 4.95), "5 falhas seguidas")
    _seta(ax, (10.2, 3.9), (8.1, 1.5))
    _rotulo(ax, (10.0, 2.55), "passados 15 s,\nna próxima busca")
    _seta(ax, (7.3, 1.9), (9.4, 3.9))
    _rotulo(ax, (7.6, 2.95), "teste falhou")
    _seta(ax, (4.9, 1.4), (2.0, 3.9))
    _rotulo(ax, (2.8, 2.35), "teste com sucesso")
    _seta(ax, (0.1, 6.0), (1.0, 5.4))
    ax.text(0.1, 6.15, "início", fontsize=11, style="italic")
    destino.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(destino, dpi=160, bbox_inches="tight", facecolor="white")
    plt.close(fig)


def main() -> None:
    """Gera todos os diagramas desenhados por script."""
    raiz = Path(__file__).resolve().parent.parent
    destino = raiz / "docs" / "diagramas"
    desenhar_casos_de_uso(destino / "casos-de-uso.png")
    desenhar_casos_de_uso(destino / "casos-de-uso-slide.png", escala_fonte=1.25)
    desenhar_casos_de_uso_t2(destino / "casos-de-uso-t2.png")
    desenhar_arquitetura_t2(destino / "arquitetura-t2.png")
    desenhar_componentes_t2(destino / "componentes-t2.png")
    desenhar_sequencia_t2(destino / "sequencia-t2.png")
    desenhar_circuit_breaker_t2(destino / "circuit-breaker-t2.png")


if __name__ == "__main__":
    main()
