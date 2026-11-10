# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false
"""Geracao dos graficos do relatorio de experimentos.

Os dados chegam como tuplas simples para manter este modulo independente das
dataclasses de experimentos: ``(latencia_ms, sequencial_ms, concorrente_ms)``
e ``(clientes, throughput_qps)``.  A paleta acompanha a apresentacao.
"""

from __future__ import annotations

from collections.abc import Sequence
from pathlib import Path

CORAL = "#E76F51"
TEAL = "#2A9D8F"
CREAM = "#F7F4EC"
MUTED = "#5E6E69"


def gerar_graficos(
    latencias: Sequence[tuple[float, float, float]],
    clientes: Sequence[tuple[int, float]],
    destino: Path,
) -> list[Path]:
    """Gera os tres graficos obrigatorios e devolve os caminhos criados."""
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
    eixo.plot(
        [item[0] for item in clientes],
        [item[1] for item in clientes],
        marker="o",
        color=TEAL,
        linewidth=2.4,
    )
    eixo.set_xticks([item[0] for item in clientes])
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
