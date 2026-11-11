# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
"""Geracao dos graficos do relatorio de experimentos.

Os dados chegam como tuplas simples para manter este modulo independente das
dataclasses de experimentos: ``(latencia_ms, sequencial_ms, concorrente_ms)``
e ``(clientes, throughput_qps, ic95_qps)``.  A paleta acompanha a apresentacao.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path
from typing import Any

CORAL = "#E76F51"
TEAL = "#2A9D8F"
CREAM = "#F7F4EC"
MUTED = "#5E6E69"


def gerar_graficos(
    latencias: Sequence[tuple[float, float, float]],
    clientes: Sequence[tuple[int, float, float]],
    destino: Path,
) -> list[Path]:
    """Gera os tres graficos obrigatorios e devolve os caminhos criados.

    A vazao com clientes traz barras de erro com o IC de 95% entre rodadas.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    destino.mkdir(parents=True, exist_ok=True)
    caminhos: list[Path] = []
    xs = [item[0] for item in latencias]
    seq = [item[1] for item in latencias]
    conc = [item[2] for item in latencias]

    figura, eixo = plt.subplots(figsize=(7.6, 4.4), facecolor=CREAM)
    eixo.set_facecolor(CREAM)
    eixo.plot(xs, seq, marker="o", label="Sequencial", color=CORAL, linewidth=2.4)
    eixo.plot(xs, conc, marker="s", label="Concorrente", color=TEAL, linewidth=2.4)
    eixo.set_xlabel("Latência artificial por serviço (ms)", color=MUTED)
    eixo.set_ylabel("Tempo médio (ms)", color=MUTED)
    eixo.set_title("Tempo médio: sequencial vs concorrente", color="#1B2A27", fontsize=13)
    eixo.grid(True, alpha=0.25)
    eixo.legend(frameon=False)
    for lado in ("top", "right"):
        eixo.spines[lado].set_visible(False)
    figura.tight_layout()
    caminho = destino / "tempo_vs_latencia.png"
    figura.savefig(caminho, dpi=180, facecolor=figura.get_facecolor())
    plt.close(figura)
    caminhos.append(caminho)

    figura, eixo = plt.subplots(figsize=(7.6, 4.4), facecolor=CREAM)
    eixo.set_facecolor(CREAM)
    eixo.bar(
        [f"{item[0]:.0f} ms" for item in latencias],
        [item[1] / item[2] if item[2] > 0 else 0.0 for item in latencias],
        color=TEAL,
    )
    eixo.axhline(1.0, color=MUTED, linestyle="--", linewidth=1)
    eixo.set_xlabel("Latência artificial por serviço", color=MUTED)
    eixo.set_ylabel("Speedup (sequencial / concorrente)", color=MUTED)
    eixo.set_title("Ganho da concorrência por latência", color="#1B2A27", fontsize=13)
    eixo.grid(True, axis="y", alpha=0.25)
    for lado in ("top", "right"):
        eixo.spines[lado].set_visible(False)
    figura.tight_layout()
    caminho = destino / "speedup_por_latencia.png"
    figura.savefig(caminho, dpi=180, facecolor=figura.get_facecolor())
    plt.close(figura)
    caminhos.append(caminho)

    figura, eixo = plt.subplots(figsize=(7.6, 4.4), facecolor=CREAM)
    eixo.set_facecolor(CREAM)
    eixo.errorbar(
        [item[0] for item in clientes],
        [item[1] for item in clientes],
        yerr=[item[2] for item in clientes],
        marker="o",
        color=TEAL,
        linewidth=2.4,
        capsize=4,
    )
    eixo.set_xscale("log", base=2)
    eixo.set_xticks([item[0] for item in clientes], [str(item[0]) for item in clientes])
    eixo.set_xlabel("Clientes simultâneos", color=MUTED)
    eixo.set_ylabel("Consultas por segundo", color=MUTED)
    eixo.set_title("Vazão com múltiplos clientes", color="#1B2A27", fontsize=13)
    eixo.grid(True, alpha=0.25)
    for lado in ("top", "right"):
        eixo.spines[lado].set_visible(False)
    figura.tight_layout()
    caminho = destino / "throughput_clientes.png"
    figura.savefig(caminho, dpi=180, facecolor=figura.get_facecolor())
    plt.close(figura)
    caminhos.append(caminho)
    return caminhos


def _salvar(plt: Any, figura: Any, caminho: Path) -> Path:
    figura.tight_layout()
    figura.savefig(caminho, dpi=180, facecolor=figura.get_facecolor())
    plt.close(figura)
    return caminho


def _estilizar(eixo: Any, titulo: str, *, grade: str = "both") -> None:
    eixo.set_facecolor(CREAM)
    eixo.set_title(titulo, color="#1B2A27", fontsize=13)
    eixo.grid(True, axis=grade, alpha=0.25)
    for lado in ("top", "right"):
        eixo.spines[lado].set_visible(False)


def gerar_graficos_extras(
    heterogeneo: tuple[float, float, float, float, float, float],
    executor: Sequence[tuple[int, float, float, float]],
    falhas: Sequence[tuple[str, float | None, float]],
    destino: Path,
) -> list[Path]:
    """Gera os graficos dos experimentos 5 (falhas), 6 (latencias) e 8 (executor).

    ``heterogeneo`` = ``(seq_ms, seq_ic95, conc_ms, conc_ic95, soma_ms, maximo_ms)``;
    ``executor`` = ``(max_workers, qps, ic95_qps, teorico_qps)``;
    ``falhas`` = ``(rotulo, deteccao_ms ou None, total_ms)``.
    """
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    destino.mkdir(parents=True, exist_ok=True)
    caminhos: list[Path] = []

    seq, seq_ic, conc, conc_ic, soma, maximo = heterogeneo
    figura, eixo = plt.subplots(figsize=(7.6, 4.4), facecolor=CREAM)
    eixo.bar(
        ["Sequencial", "Concorrente"],
        [seq, conc],
        yerr=[seq_ic, conc_ic],
        color=[CORAL, TEAL],
        capsize=5,
        width=0.5,
    )
    eixo.axhline(soma, color=CORAL, linestyle="--", linewidth=1.2)
    eixo.axhline(maximo, color=TEAL, linestyle="--", linewidth=1.2)
    folga = 0.04 * soma
    eixo.text(
        1.42, soma + folga / 2, f"soma das latências = {soma:.0f} ms", color=CORAL, ha="right"
    )
    eixo.text(
        1.42,
        max(maximo, conc + conc_ic) + folga,
        f"maior latência = {maximo:.0f} ms",
        color=TEAL,
        ha="right",
    )
    eixo.set_ylabel("Tempo médio (ms)", color=MUTED)
    _estilizar(eixo, "Latências diferentes: soma (sequencial) vs máximo (concorrente)", grade="y")
    caminhos.append(_salvar(plt, figura, destino / "latencias_heterogeneas.png"))

    figura, eixo = plt.subplots(figsize=(7.6, 4.4), facecolor=CREAM)
    workers = [str(item[0]) for item in executor]
    eixo.bar(
        workers,
        [item[1] for item in executor],
        yerr=[item[2] for item in executor],
        color=TEAL,
        capsize=4,
        label="Medido",
    )
    eixo.plot(
        workers,
        [item[3] for item in executor],
        color=CORAL,
        linestyle="--",
        marker="o",
        label="Limite teórico",
    )
    eixo.set_xlabel("Threads do executor do agregador (max_workers)", color=MUTED)
    eixo.set_ylabel("Consultas por segundo", color=MUTED)
    eixo.legend(frameon=False)
    _estilizar(eixo, "Saturação do executor (16 clientes simultâneos)", grade="y")
    caminhos.append(_salvar(plt, figura, destino / "saturacao_executor.png"))

    figura, eixo = plt.subplots(figsize=(7.6, 4.4), facecolor=CREAM)
    posicoes = list(range(len(falhas)))
    eixo.barh(
        [p + 0.2 for p in posicoes],
        [item[2] for item in falhas],
        height=0.38,
        color=MUTED,
        label="Tempo total da consulta",
    )
    eixo.barh(
        [p - 0.2 for p in posicoes],
        [item[1] or 0.0 for item in falhas],
        height=0.38,
        color=CORAL,
        label="Falha detectada em",
    )
    eixo.set_yticks(posicoes, [item[0] for item in falhas])
    eixo.invert_yaxis()
    eixo.set_xlabel("Tempo (ms)", color=MUTED)
    eixo.legend(frameon=False, loc="upper right")
    _estilizar(eixo, "Quando cada falha é percebida", grade="x")
    caminhos.append(_salvar(plt, figura, destino / "falhas_deteccao.png"))
    return caminhos
