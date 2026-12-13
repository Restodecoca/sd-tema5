# pyright: reportUnknownMemberType=false, reportUnknownVariableType=false, reportUnknownArgumentType=false
"""Tabelas (Markdown) e graficos do relatorio experimental, a partir do JSON dos resultados."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from backend.config import NOMES
from experimentos.ambiente import LOJAS
from sd_tema5.estatistica import formatar_tabela_markdown
from sd_tema5.graficos import CORAL, CREAM, MUTED, TEAL

AMBAR = "#E9C46A"
AZUL = "#264653"
VINHO = "#9B2226"
COR_SITUACAO = {
    "sucesso": TEAL,
    "timeout": CORAL,
    "erro_conexao": VINHO,
    "erro_http": VINHO,
    "circuito_aberto": AZUL,
}
COR_CIRCUITO = {"fechado": TEAL, "meio_aberto": AMBAR, "aberto": CORAL}
ROTULO_SITUACAO = {
    "sucesso": "respondeu",
    "timeout": "timeout",
    "erro_conexao": "sem conexão",
    "erro_http": "erro HTTP",
    "circuito_aberto": "bloqueada pelo circuito",
}


def _num(valor: float | None, casas: int = 1) -> str:
    return (
        "—"
        if valor is None
        else f"{valor:,.{casas}f}".replace(",", "X").replace(".", ",").replace("X", ".")
    )


def _nome(loja: str) -> str:
    return NOMES.get(loja, loja)


def gerar_relatorio(resultados: dict[str, Any], saida: Path) -> None:
    """Grava ``tabelas.md`` e os graficos em ``graficos/``; pula o que nao foi executado."""
    saida.mkdir(parents=True, exist_ok=True)
    pasta = saida / "graficos"
    pasta.mkdir(exist_ok=True)
    geradores = (
        ("exp1", _tabelas_1, _grafico_1),
        ("exp2", _tabelas_2, _grafico_2),
        ("exp3", _tabelas_3, _grafico_3),
        ("exp4", _tabelas_4, _grafico_4),
        ("exp5", _tabelas_5, _grafico_5),
        ("exp6", _tabelas_6, _grafico_6),
    )
    partes = ["# Resultados dos experimentos (Trabalho 2)\n", _cabecalho(resultados.get("meta"))]
    for chave, tabelas, grafico in geradores:
        if chave in resultados:
            partes.append(tabelas(resultados[chave]))
            grafico(resultados[chave], pasta)
    (saida / "tabelas.md").write_text("\n".join(partes) + "\n", "utf-8")


def _cabecalho(meta: dict[str, Any] | None) -> str:
    if not meta:
        return ""
    return (
        f"Execução em {meta['data']} (perfil {meta['perfil']}, dados {meta['dados']}), "
        f"Python {meta['python']}, {meta['sistema']}. "
        f"{meta.get('local', 'Todos os processos na mesma máquina.')}\n"
    )


# --- tabelas -----------------------------------------------------------------------------
def _tabelas_1(d: dict[str, Any]) -> str:
    r = d["resumo"]
    produtos = {
        loja: sum(b["servicos"][loja]["total"] for b in d["buscas"]) / len(d["buscas"])
        for loja in LOJAS
    }
    linhas: list[list[str]] = []
    for loja in LOJAS:
        s = r["por_servico"][loja]
        linhas.append(_linha_tempo(_nome(loja), s, _num(produtos[loja])))
    linhas.append(
        _linha_tempo(
            "**Soma dos serviços** (se fossem consultados em sequência)",
            r["soma_dos_servicos"],
            "—",
        )
    )
    linhas.append(_linha_tempo("**Backend** (consulta paralela e consolidação)", r["backend"], "—"))
    linhas.append(_linha_tempo("**Cliente** (ponta a ponta)", r["cliente"], "—"))
    cab = ["Medida", "Média (ms)", "± IC 95%", "Mediana", "P95", "Desvio", "Produtos/busca"]
    por_termo = [
        [t, _num(v["produtos"]), _num(v["comparaveis"])] for t, v in r["por_termo"].items()
    ]
    frio = ""
    if "frio" in r:
        frio_linhas = [
            [_nome(loja), _num(r["por_servico"][loja]["media"]), _num(r["frio"][loja]["media"])]
            for loja in LOJAS
        ]
        frio = "\n\nTempo por farmácia, medido no backend:\n\n" + formatar_tabela_markdown(
            ["Farmácia", "Conexão reaproveitada (ms)", "Conexão nova (ms)"], frio_linhas
        )
    return (
        "\n## Experimento 1: funcionamento normal\n\n"
        f"{r['cliente']['n']} buscas com os quatro serviços no ar, {r['completas']} completas.\n\n"
        + formatar_tabela_markdown(cab, linhas)
        + "\n\nResultados recebidos por termo (média por busca):\n\n"
        + formatar_tabela_markdown(["Termo", "Produtos", "Comparáveis (2+ farmácias)"], por_termo)
        + frio
        + "\n"
    )


def _linha_tempo(nome: str, s: dict[str, Any], produtos: str) -> list[str]:
    return [
        nome,
        _num(s["media"]),
        _num(s["ic95"]),
        _num(s["mediana"]),
        _num(s["p95"]),
        _num(s["desvio"]),
        produtos,
    ]


def _tabelas_2(d: dict[str, Any]) -> str:
    linhas = []
    for g in d["resumo"].values():
        c, st = g["cliente"], g["status"]
        linhas.append([
            g["alvo"], _num(g["atraso_ms"], 0), _num(c["media"]), _num(c["ic95"]), _num(c["p95"]),
            f"{st['completo']} / {st['parcial']} / {st['indisponivel']}",
            _num(g["tentativas_no_alvo"], 2), _num(g["produtos"]),
        ])  # fmt: skip
    cab = [
        "Atraso aplicado em",
        "Atraso (ms)",
        "Tempo médio (ms)",
        "± IC 95%",
        "P95",
        "Completas / parciais / indisponíveis",
        "Tentativas no serviço lento",
        "Produtos",
    ]
    return (
        "\n## Experimento 2: latência\n\n"
        f"Timeout de {_num(d['timeout_s'] * 1000, 0)} ms por tentativa; "
        + d.get("nota", "Circuit Breaker desativado para medir só o efeito de timeout e retry.")
        + "\n\n"
        + formatar_tabela_markdown(cab, linhas)
        + "\n"
    )


def _tabelas_3(d: dict[str, Any]) -> str:
    linhas = []
    for variante, g in d["resumo"].items():
        c = g["cliente"]
        linhas.append([
            variante, g["buscas"], f"{g['parciais']}/{g['buscas']}", _num(g["outros_ok"], 2),
            _num(c["media"]), _num(c["ic95"]), _num(c["p95"]), _num(g["tentativas_no_alvo"], 2),
            f"{g['falha_registrada']}/{g['buscas']}",
        ])  # fmt: skip
    cab = [
        "Situação de " + _nome(d["alvo"]),
        "Buscas",
        "Resultado parcial",
        "Outros serviços ok (de 3)",
        "Tempo médio (ms)",
        "± IC 95%",
        "P95",
        "Tentativas no serviço",
        "Falha registrada",
    ]
    return (
        "\n## Experimento 3: serviço indisponível\n\n"
        + formatar_tabela_markdown(cab, linhas)
        + "\n"
    )


def _tabelas_4(d: dict[str, Any]) -> str:
    linhas = []
    for nome, e in d["execucoes"].items():
        r = e["resumo"]
        c = r["cliente_na_falha"]
        linhas.append([
            nome, r["buscas"], r["buscas_na_falha"], _num(c["media"]), _num(c["max"]),
            r["chamadas_ao_servico_na_falha"], r["bloqueadas_pelo_circuito"],
            _num(r["abriu_apos_s"]), _num(r["fechou_apos_s"]),
        ])  # fmt: skip
    cab = [
        "Configuração",
        "Buscas",
        "Buscas na fase de falha",
        "Tempo médio na falha (ms)",
        "Pior tempo (ms)",
        "Chamadas HTTP ao serviço na falha",
        "Buscas que o circuito bloqueou",
        "Circuito abriu (s após a falha)",
        "Circuito fechou (s após o fim da falha)",
    ]
    f, p = d["fases"], d["politica"]
    transicoes = [
        [_num(x["t"]), f"{x['de']} → {x['para']}", x["motivo"]]
        for x in d["execucoes"]["com circuit breaker"]["transicoes"]
    ]
    return (
        "\n## Experimento 4: falhas recorrentes e Circuit Breaker\n\n"
        f"{_nome(d['alvo'])} com atraso de {_num(d['atraso_ms'], 0)} ms (acima do timeout de "
        f"{_num(p['timeout_s'] * 1000, 0)} ms) entre {_num(f['falha_a_partir_de_s'])} s e "
        f"{_num(f['falha_ate_s'])} s; circuito abre com {p['limite_falhas']} falhas seguidas e "
        f"espera {_num(p['tempo_aberto_s'])} s antes de testar de novo.\n\n"
        + formatar_tabela_markdown(cab, linhas)
        + "\n\nTransições do circuito (com Circuit Breaker):\n\n"
        + formatar_tabela_markdown(["Instante (s)", "Transição", "Motivo"], transicoes)
        + "\n"
    )


def _tabelas_5(d: dict[str, Any]) -> str:
    linhas = []
    for serie, niveis in d["series"].items():
        for n in niveis.values():
            lat = n["latencia"]
            linhas.append([
                serie, n["clientes"], n["buscas"], f"{_num(n['vazao'])} ± {_num(n['vazao_ic95'])}",
                _num(lat["media"]), _num(lat["p95"]), _num(lat["max"]), n["erros"],
            ])  # fmt: skip
    cab = [
        "Série",
        "Clientes simultâneos",
        "Buscas",
        "Vazão (buscas/s)",
        "Latência média (ms)",
        "P95 (ms)",
        "Máx (ms)",
        "Buscas sem resultado completo",
    ]
    return (
        "\n## Experimento 5: múltiplas requisições simultâneas\n\n"
        f"Cada cliente faz {d['buscas_por_cliente']} buscas em sequência; todos começam juntos. "
        "Vazão: média e IC de 95% entre rodadas.\n\n" + formatar_tabela_markdown(cab, linhas) + "\n"
    )


def _tabelas_6(d: dict[str, Any]) -> str:
    r = d["resumo"]
    queda, volta = d.get("rotulos", ["Processo encerrado", "Processo religado (pronto)"])
    pares = [
        (f"{queda} em", f"{_num(r['queda_em_s'])} s"),
        ("Primeira busca com falha do serviço", f"{_num(r['primeira_falha_em_s'])} s"),
        ("Circuito abriu em", f"{_num(r['circuito_abriu_em_s'])} s"),
        (f"{volta} em", f"{_num(r['religado_em_s'])} s"),
        ("Primeira resposta do serviço após religar", f"{_num(r['primeiro_sucesso_em_s'])} s"),
        ("Circuito fechou em", f"{_num(r['circuito_fechou_em_s'])} s"),
        ("Tempo de recuperação após religar", f"{_num(r['recuperacao_apos_religar_s'])} s"),
        ("Buscas durante a queda (parciais)", f"{r['buscas_durante_a_queda']} ({r['parciais_durante_a_queda']})"),
        ("Demais serviços sempre responderam", "sim" if r["outros_servicos_sempre_ok"] else "não"),
        ("Backend reiniciado", "não"),
    ]  # fmt: skip
    transicoes = [[_num(x["t"]), f"{x['de']} → {x['para']}", x["motivo"]] for x in d["transicoes"]]
    return (
        f"\n## Experimento 6: recuperação do serviço\n\nServiço: {_nome(d['alvo'])}; "
        f"tempo de espera do circuito {_num(d['politica']['tempo_aberto_s'])} s.\n\n"
        + formatar_tabela_markdown(["Marco", "Valor"], [list(p) for p in pares])
        + "\n\nTransições do circuito:\n\n"
        + formatar_tabela_markdown(["Instante (s)", "Transição", "Motivo"], transicoes)
        + "\n"
    )


# --- graficos ------------------------------------------------------------------------------
def _pyplot() -> Any:
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    return plt


def _eixo(plt: Any, largura: float = 8.0, altura: float = 4.6, **kw: Any) -> tuple[Any, Any]:
    figura, eixos = plt.subplots(figsize=(largura, altura), facecolor=CREAM, **kw)
    for eixo in eixos.flat if hasattr(eixos, "flat") else [eixos]:
        eixo.set_facecolor(CREAM)
        eixo.grid(True, alpha=0.25)
        for lado in ("top", "right"):
            eixo.spines[lado].set_visible(False)
    return figura, eixos


def _salvar(plt: Any, figura: Any, caminho: Path) -> None:
    figura.tight_layout()
    figura.savefig(caminho, dpi=170, facecolor=figura.get_facecolor())
    plt.close(figura)


def _grafico_1(d: dict[str, Any], pasta: Path) -> None:
    plt = _pyplot()
    r = d["resumo"]
    rotulos = [_nome(loja) for loja in LOJAS] + [
        "Backend\n(paralelo)",
        "Soma dos serviços\n(sequencial)",
    ]
    medidas = [r["por_servico"][loja] for loja in LOJAS] + [r["backend"], r["soma_dos_servicos"]]
    cores = [TEAL] * len(LOJAS) + [AZUL, CORAL]
    figura, eixo = _eixo(plt)
    eixo.barh(
        rotulos,
        [m["media"] for m in medidas],
        xerr=[m["ic95"] for m in medidas],
        color=cores,
        ecolor=MUTED,
        capsize=3,
    )
    eixo.invert_yaxis()
    eixo.set_xlabel("Tempo médio (ms), com IC de 95%", color=MUTED)
    eixo.set_title("Experimento 1: tempo de cada serviço e da consulta completa", fontsize=12)
    _salvar(plt, figura, pasta / "exp1_tempos.png")


def _grafico_2(d: dict[str, Any], pasta: Path) -> None:
    plt = _pyplot()
    figura, eixo = _eixo(plt)
    atrasos = sorted({g["atraso_ms"] for g in d["resumo"].values()})
    # "Todos" vai por baixo e mais grosso: as duas curvas coincidem (consulta em paralelo).
    estilos = (("todos os servicos", CORAL, "s", 5.5, 8), ("um servico", TEAL, "o", 2.0, 5))
    for alvo, cor, marca, largura, tamanho in estilos:
        grupos = [d["resumo"][f"{alvo}|{a:g}"] for a in atrasos]
        eixo.errorbar(
            atrasos,
            [g["cliente"]["media"] for g in grupos],
            yerr=[g["cliente"]["ic95"] for g in grupos],
            label=f"Atraso em {alvo.replace('servico', 'serviço')}",
            color=cor,
            marker=marca,
            markersize=tamanho,
            linewidth=largura,
            capsize=3,
            zorder=3 if alvo == "um servico" else 2,
        )
    base = d["resumo"][f"todos os servicos|{atrasos[0]:g}"]["cliente"]["media"]
    eixo.plot(
        atrasos,
        [base + 4 * a for a in atrasos],
        "--",
        color=MUTED,
        label="Consulta em sequência (soma dos atrasos)",
    )
    eixo.axvline(d["timeout_s"] * 1000, color=AZUL, linestyle=":", label="Timeout por tentativa")
    eixo.set_xlabel("Atraso artificial por serviço (ms)", color=MUTED)
    eixo.set_ylabel("Tempo médio da busca (ms)", color=MUTED)
    eixo.set_title("Experimento 2: efeito da latência no tempo de resposta", fontsize=12)
    eixo.legend(frameon=False, fontsize=8)
    _salvar(plt, figura, pasta / "exp2_latencia.png")


def _grafico_3(d: dict[str, Any], pasta: Path) -> None:
    plt = _pyplot()
    figura, eixo = _eixo(plt, altura=4.4)
    variantes = list(d["resumo"])
    medidas = [d["resumo"][v]["cliente"] for v in variantes]
    cores = [TEAL if i == 0 else CORAL for i in range(len(variantes))]
    eixo.bar(
        range(len(variantes)),
        [m["media"] for m in medidas],
        yerr=[m["ic95"] for m in medidas],
        color=cores,
        ecolor=MUTED,
        capsize=4,
    )
    eixo.set_xticks(range(len(variantes)), [v.replace(" (", "\n(") for v in variantes], fontsize=8)
    for i, v in enumerate(variantes):
        g = d["resumo"][v]
        eixo.annotate(
            f"{g['parciais']}/{g['buscas']} parciais",
            (i, medidas[i]["media"]),
            ha="center",
            va="bottom",
            fontsize=8,
            color=MUTED,
            xytext=(0, 4),
            textcoords="offset points",
        )
    eixo.set_ylabel("Tempo médio da busca (ms)", color=MUTED)
    eixo.set_title(
        f"Experimento 3: {_nome(d['alvo'])} indisponível, o restante continua", fontsize=12
    )
    _salvar(plt, figura, pasta / "exp3_indisponibilidade.png")


def _linha_do_tempo(
    eixo: Any, execucao: dict[str, Any], alvo: str, ligar: float | None, desligar: float | None
) -> None:
    """Tempo de cada busca ao longo do experimento, colorido pela situacao do servico alvo."""
    if ligar is not None and desligar is not None:
        eixo.axvspan(ligar, desligar, color=CORAL, alpha=0.08)
    for situacao, cor in COR_SITUACAO.items():
        pontos = [
            b
            for b in execucao["buscas"]
            if b["servicos"] and b["servicos"][alvo]["situacao"] == situacao
        ]
        if pontos:
            eixo.scatter(
                [b["t"] for b in pontos],
                [b["cliente_ms"] for b in pontos],
                s=22,
                color=cor,
                label=f"{_nome(alvo)}: {ROTULO_SITUACAO[situacao]}",
                zorder=3,
            )
    vistos: set[str] = set()
    for x in execucao["transicoes"]:
        rotulo = None if x["para"] in vistos else f"circuito passa a {x['para'].replace('_', '-')}"
        vistos.add(x["para"])
        eixo.axvline(
            x["t"], color=COR_CIRCUITO[x["para"]], linestyle="--", linewidth=1.3, label=rotulo
        )
    eixo.set_ylabel("Tempo da busca (ms)", color=MUTED)


def _grafico_4(d: dict[str, Any], pasta: Path) -> None:
    plt = _pyplot()
    quantas = len(d["execucoes"])
    figura, grade = _eixo(
        plt, 8.4, 3.2 * quantas, nrows=quantas, sharex=True, sharey=True, squeeze=False
    )
    eixos = grade[:, 0]
    f = d["fases"]
    for eixo, (nome, execucao) in zip(eixos, d["execucoes"].items(), strict=True):
        r = execucao["resumo"]
        _linha_do_tempo(eixo, execucao, d["alvo"], r["falha_ligada_s"], r["falha_desligada_s"])
        eixo.set_title(
            f"{nome}: falha de {f['falha_a_partir_de_s']:g} s a {f['falha_ate_s']:g} s (faixa rosada)",
            fontsize=10,
        )
    eixos[0].legend(frameon=False, fontsize=7, loc="upper right")
    eixos[-1].set_xlabel("Tempo desde o início (s)", color=MUTED)
    figura.suptitle(
        "Experimento 4: Circuit Breaker evita esperar por um serviço que falha", fontsize=12
    )
    _salvar(plt, figura, pasta / "exp4_circuit_breaker.png")


def _grafico_5(d: dict[str, Any], pasta: Path) -> None:
    plt = _pyplot()
    figura, eixos = _eixo(plt, 10.0, 4.4, ncols=2)
    xs_clientes = [n["clientes"] for n in next(iter(d["series"].values())).values()]
    for (serie, niveis), cor in zip(d["series"].items(), (TEAL, CORAL), strict=False):
        xs = [n["clientes"] for n in niveis.values()]
        eixos[0].errorbar(
            xs,
            [n["vazao"] for n in niveis.values()],
            yerr=[n["vazao_ic95"] for n in niveis.values()],
            label=serie,
            color=cor,
            marker="o",
            linewidth=2.2,
            capsize=3,
        )
        eixos[1].plot(
            xs,
            [n["latencia"]["p95"] for n in niveis.values()],
            label=serie,
            color=cor,
            marker="o",
            linewidth=2.2,
        )
    for eixo, titulo, y in (
        (eixos[0], "Vazão", "Buscas por segundo"),
        (eixos[1], "Latência (P95)", "Tempo da busca (ms)"),
    ):
        eixo.set_xscale("log")
        eixo.set_xticks(xs_clientes, [str(x) for x in xs_clientes])
        eixo.minorticks_off()
        eixo.set_xlabel("Clientes simultâneos", color=MUTED)
        eixo.set_ylabel(y, color=MUTED)
        eixo.set_title(titulo, fontsize=11)
    eixos[0].legend(frameon=False, fontsize=8)
    figura.suptitle("Experimento 5: múltiplas requisições simultâneas", fontsize=12)
    _salvar(plt, figura, pasta / "exp5_concorrencia.png")


def _grafico_6(d: dict[str, Any], pasta: Path) -> None:
    plt = _pyplot()
    figura, eixos = _eixo(
        plt, 8.4, 5.4, nrows=2, sharex=True, gridspec_kw={"height_ratios": [4, 1]}
    )
    queda = next(a for a in d["acoes"] if a["acao"] == "processo encerrado")["t_inicio"]
    volta = next(a for a in d["acoes"] if a["acao"] == "processo religado")["t_fim"]
    _linha_do_tempo(eixos[0], d, d["alvo"], queda, volta)
    eixos[0].legend(frameon=False, fontsize=7, loc="upper right")
    eixos[0].set_title(
        " · ".join(
            f"{rotulo} em {instante:g} s"
            for rotulo, instante in zip(
                d.get("rotulos", ["processo encerrado", "processo religado"]),
                (queda, volta),
                strict=True,
            )
        ),
        fontsize=10,
    )
    fim = max(b["t"] for b in d["buscas"])
    estado, desde = "fechado", 0.0
    mudancas: list[tuple[float, str]] = [(x["t"], x["para"]) for x in d["transicoes"]]
    for instante, proximo in [*mudancas, (fim, "fim")]:
        eixos[1].axvspan(desde, instante, color=COR_CIRCUITO[estado], alpha=0.5)
        if instante - desde > 0.07 * fim:  # so rotula faixas largas o bastante
            eixos[1].text(
                (desde + instante) / 2,
                0.5,
                estado.replace("_", "-"),
                ha="center",
                va="center",
                fontsize=8,
                transform=eixos[1].get_xaxis_transform(),
            )
        estado, desde = proximo, instante
    eixos[1].set_yticks([])
    eixos[1].set_ylabel("Circuito", color=MUTED)
    eixos[1].set_xlabel("Tempo desde o início (s)", color=MUTED)
    figura.suptitle(
        "Experimento 6: o backend volta a consultar o serviço sem reiniciar", fontsize=12
    )
    _salvar(plt, figura, pasta / "exp6_recuperacao.png")
