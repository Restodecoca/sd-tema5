"""Frontend opcional em Streamlit para demonstrar o agregador.

A interface nao e obrigatoria pelo enunciado; ela consome o mesmo protocolo TCP
do cliente de linha de comando. Execute, a partir da raiz do projeto, com:

    uv sync --extra web
    uv run streamlit run web/app.py

O agregador deve estar em execucao (por exemplo, ``sd-tema5 demo --manter``).
"""

from __future__ import annotations

import sys
from pathlib import Path
from typing import cast

import streamlit as st

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from sd_tema5.cliente import ClienteAgregador, ErroAgregador, formatar_moeda
from sd_tema5.dados import CESTA_DEMO
from sd_tema5.mensagens import (
    Criterio,
    Modo,
    RespostaConsulta,
    RespostaStats,
)
from sd_tema5.protocolo import ErroProtocolo

ERROS_DE_REDE = (OSError, ErroAgregador, ErroProtocolo)
COR_DESTAQUE = "#14B8A6"
ALTURA_METRICA = 130

CATEGORIAS = ("todas", "medicamentos", "saude", "higiene")
CRITERIOS = ("preco", "nome", "estoque")
ROTULO_CRITERIO = {"preco": "menor preço", "nome": "nome (A-Z)", "estoque": "maior estoque"}
MODO_AMBOS = "comparar os dois"
MODOS = ("concorrente", "sequencial", MODO_AMBOS)

PRODUTOS_CESTA = (
    "dipirona",
    "paracetamol",
    "ibuprofeno",
    "omeprazol",
    "loratadina",
    "soro",
    "curativo",
    "alcool",
    "sabonete",
    "shampoo",
    "protetor",
    "escova",
    "desodorante",
)


def conectar(host: str, porta: int, *, espera_s: float = 8.0) -> ClienteAgregador:
    """Abre uma conexao com o agregador usando os parametros da barra lateral."""
    return ClienteAgregador(host, porta, timeout_s=espera_s)


def fontes_ativas(host: str, porta: int) -> int | None:
    """Pergunta ao agregador quantas fontes ele tem; ``None`` se ele nao responder."""
    try:
        with conectar(host, porta, espera_s=1.0) as cliente:
            return cliente.ping().fontes
    except ERROS_DE_REDE:
        return None


def metricas(resposta: RespostaConsulta) -> None:
    """Mostra os tempos e o ganho da consulta."""
    total = resposta.tempos.total_ms
    sequencial = resposta.tempos.sequencial_equivalente_ms
    ganho = sequencial / total if total > 0 else 0.0
    colunas = st.columns(3)
    colunas[0].metric("Tempo total", f"{total:.1f} ms", border=True, height=ALTURA_METRICA)
    colunas[1].metric(
        "Soma dos tempos das fontes",
        f"{sequencial:.1f} ms",
        help="Quanto levaria se as fontes fossem consultadas uma de cada vez.",
        border=True,
        height=ALTURA_METRICA,
    )
    colunas[2].metric(
        "Ganho sobre o sequencial", f"{ganho:.1f}x", border=True, height=ALTURA_METRICA
    )


def avisos(resposta: RespostaConsulta) -> None:
    """Exibe falhas parciais das fontes."""
    for falha in resposta.falhas:
        st.warning(f"Fonte indisponível: {falha.fonte} ({falha.tipo}) - {falha.erro}")


def grafico_tempos(resposta: RespostaConsulta) -> None:
    """Barras com o tempo de resposta de cada farmácia."""
    por_fonte = resposta.tempos.por_fonte
    st.bar_chart(
        {"Farmácia": list(por_fonte), "Tempo (ms)": list(por_fonte.values())},
        x="Farmácia",
        y="Tempo (ms)",
        x_label="",
        horizontal=True,
        color=COR_DESTAQUE,
        height=40 * len(por_fonte) + 70,
    )


def tabela_resultados(resposta: RespostaConsulta) -> None:
    """Tabela de ofertas, destacando o menor preço e a diferença para ele."""
    melhor = resposta.melhor
    maior_estoque = max((item.estoque for item in resposta.resultados), default=1)
    linhas = [
        {
            "": "★" if item == melhor else "",
            "Fonte": item.fonte,
            "Produto": item.nome,
            "Preço": formatar_moeda(item.preco_centavos),
            "Diferença": (
                "menor preço"
                if melhor is None or item.preco_centavos <= melhor.preco_centavos
                else f"+ {formatar_moeda(item.preco_centavos - melhor.preco_centavos)}"
            ),
            "Estoque": item.estoque,
        }
        for item in resposta.resultados
    ]
    st.dataframe(
        linhas,
        width="stretch",
        hide_index=True,
        column_config={
            "": st.column_config.TextColumn(width="extra-small"),
            "Estoque": st.column_config.ProgressColumn(
                "Estoque", min_value=0, max_value=max(maior_estoque, 1), format="%d un."
            ),
        },
    )


def mostrar_consulta(resposta: RespostaConsulta) -> None:
    """Resultado completo de uma consulta de produto."""
    if resposta.melhor is not None:
        st.success(
            f"**Menor preço: {formatar_moeda(resposta.melhor.preco_centavos)}** em "
            f"{resposta.melhor.fonte} — {resposta.melhor.nome}"
        )
    elif not resposta.falhas:
        st.info("Nenhuma farmácia encontrou esse produto com os filtros escolhidos.")
    avisos(resposta)
    if resposta.resultados:
        tabela_resultados(resposta)
    with st.expander("Tempo de resposta por farmácia", expanded=True):
        grafico_tempos(resposta)
    with st.expander("Resposta JSON"):
        st.json(resposta.model_dump(mode="json"))


def comparar_modos(respostas: dict[str, RespostaConsulta]) -> None:
    """Coloca lado a lado a mesma consulta nos modos sequencial e concorrente."""
    sequencial = respostas["sequencial"].tempos.total_ms
    concorrente = respostas["concorrente"].tempos.total_ms
    ganho = sequencial / concorrente if concorrente > 0 else 0.0
    colunas = st.columns(3)
    colunas[0].metric("Sequencial", f"{sequencial:.1f} ms", border=True, height=ALTURA_METRICA)
    colunas[1].metric("Concorrente", f"{concorrente:.1f} ms", border=True, height=ALTURA_METRICA)
    colunas[2].metric(
        "Ganho da concorrência",
        f"{ganho:.1f}x",
        delta=f"-{sequencial - concorrente:.1f} ms",
        delta_color="inverse",  # tempo menor e bom: a seta para baixo deve ser verde
        border=True,
        height=ALTURA_METRICA,
    )


def tab_consulta(host: str, porta: int, timeout_s: float) -> None:
    """Aba de consulta de um unico produto."""
    st.subheader("Consultar preço de um produto")
    with st.form("form_consulta"):
        produto = st.text_input(
            "Produto", value="dipirona", placeholder="ex.: dipirona, soro, protetor solar"
        )
        modo = st.radio(
            "Modo de consulta",
            MODOS,
            horizontal=True,
            help="'comparar os dois' faz a mesma consulta em cada modo e mostra o ganho real.",
        )
        colunas = st.columns(3, vertical_alignment="bottom")
        ordenar = colunas[0].selectbox(
            "Ordenar por", CRITERIOS, format_func=lambda c: ROTULO_CRITERIO[c]
        )
        categoria = colunas[1].selectbox("Categoria", CATEGORIAS)
        em_estoque = colunas[2].checkbox("Somente com estoque")
        enviar = st.form_submit_button("Consultar", type="primary")
    if enviar:
        modos = ("sequencial", "concorrente") if modo == MODO_AMBOS else (modo,)
        try:
            with conectar(host, porta, espera_s=timeout_s + 3.0) as cliente:
                st.session_state["consulta"] = {
                    m: cliente.consultar(
                        produto,
                        modo=cast("Modo", m),
                        timeout_s=timeout_s,
                        ordenar=cast("Criterio", ordenar),
                        categoria=None if categoria in (None, "todas") else categoria,
                        somente_estoque=em_estoque,
                    )
                    for m in modos
                }
        except ERROS_DE_REDE as exc:
            st.error(f"Falha na consulta: {exc}")
    respostas = st.session_state.get("consulta")
    if not isinstance(respostas, dict) or not respostas:
        st.info("Informe um produto e clique em Consultar.")
        return
    respostas = cast("dict[str, RespostaConsulta]", respostas)
    if len(respostas) == 2:
        comparar_modos(respostas)
    else:
        metricas(next(iter(respostas.values())))
    mostrar_consulta(respostas.get("concorrente") or next(iter(respostas.values())))


def itens_da_cesta() -> list[tuple[str, int]]:
    """Seleção de produtos e quantidades da cesta, lida dos widgets."""
    escolhidos = st.multiselect(
        "Produtos da cesta",
        PRODUTOS_CESTA,
        default=list(CESTA_DEMO),
        accept_new_options=True,
        help="Escolha da lista ou digite outro termo de busca.",
    )
    quantidades: list[int] = []
    if escolhidos:
        st.caption("Quantidade de cada item")
        colunas = st.columns(min(len(escolhidos), 6))
        for indice, produto in enumerate(escolhidos):
            quantidades.append(
                int(
                    colunas[indice % len(colunas)].number_input(
                        produto, min_value=1, max_value=999, value=1, key=f"qtd_{produto}"
                    )
                )
            )
    return list(zip(escolhidos, quantidades, strict=True))


def ranking_da_cesta(resposta: RespostaConsulta) -> None:
    """Resumo, tabela e gráfico do custo total da cesta em cada farmácia."""
    ranking = resposta.ranking or []
    completos = [item for item in ranking if item.completo]
    if completos:
        melhor, pior = completos[0], completos[-1]
        economia = pior.total_centavos - melhor.total_centavos
        texto = f"**Cesta mais barata: {melhor.fonte} — {formatar_moeda(melhor.total_centavos)}**"
        if economia > 0:
            texto += f" (economiza {formatar_moeda(economia)} em relação à mais cara)"
        st.success(texto)
    elif ranking:
        st.warning("Nenhuma farmácia tem todos os itens da cesta.")
    if not ranking:
        return
    linhas = [
        {
            "Posição": f"{posicao}º",
            "Farmácia": item.fonte,
            "Total": formatar_moeda(item.total_centavos),
            "Situação": (
                "completa" if item.completo else f"falta: {', '.join(item.itens_faltantes)}"
            ),
        }
        for posicao, item in enumerate(ranking, start=1)
    ]
    st.dataframe(linhas, width="stretch", hide_index=True)
    st.bar_chart(
        {
            "Farmácia": [item.fonte for item in ranking],
            "Total (R$)": [item.total_centavos / 100 for item in ranking],
        },
        x="Farmácia",
        y="Total (R$)",
        x_label="",
        horizontal=True,
        color=COR_DESTAQUE,
        height=40 * len(ranking) + 70,
    )


def tab_cesta(host: str, porta: int, timeout_s: float) -> None:
    """Aba de comparação de uma cesta de produtos."""
    st.subheader("Comparar uma cesta")
    itens = itens_da_cesta()
    modo = st.radio(
        "Modo de consulta", ["concorrente", "sequencial"], horizontal=True, key="modo_cesta"
    )
    if st.button("Comparar cesta", type="primary", disabled=not itens):
        try:
            with conectar(host, porta, espera_s=timeout_s + 3.0) as cliente:
                st.session_state["cesta"] = cliente.comparar(
                    [nome for nome, _ in itens],
                    modo=cast("Modo", modo),
                    timeout_s=timeout_s,
                    quantidades=[quantidade for _, quantidade in itens],
                )
        except ERROS_DE_REDE as exc:
            st.error(f"Falha na comparação: {exc}")
    resposta = st.session_state.get("cesta")
    if not isinstance(resposta, RespostaConsulta):
        st.info("Escolha os produtos e clique em Comparar cesta.")
        return
    metricas(resposta)
    avisos(resposta)
    ranking_da_cesta(resposta)
    if resposta.melhor_por_item:
        st.markdown("**Onde comprar cada item**")
        melhores = [
            {
                "Item": item.consulta,
                "Qtd": item.quantidade,
                "Farmácia": item.fonte,
                "Produto": item.nome,
                "Preço unit.": formatar_moeda(item.preco_centavos),
                "Subtotal": formatar_moeda(item.preco_centavos * item.quantidade),
            }
            for item in resposta.melhor_por_item
        ]
        st.dataframe(melhores, width="stretch", hide_index=True)
    with st.expander("Resposta JSON"):
        st.json(resposta.model_dump(mode="json"))


def _formatar_duracao(segundos: float) -> str:
    minutos, resto = divmod(int(segundos), 60)
    horas, minutos = divmod(minutos, 60)
    if horas:
        return f"{horas} h {minutos:02d} min"
    return f"{minutos} min {resto:02d} s" if minutos else f"{resto} s"


def _painel_stats(host: str, porta: int) -> None:
    """Busca e exibe os contadores do agregador."""
    try:
        with conectar(host, porta) as cliente:
            stats = cliente.stats()
    except ERROS_DE_REDE as exc:
        st.error(f"Falha ao obter estatísticas: {exc}")
        return
    _mostrar_stats(stats)


def _mostrar_stats(stats: RespostaStats) -> None:
    colunas = st.columns(4)
    colunas[0].metric("Consultas", stats.consultas, border=True)
    colunas[1].metric("Comparações de cesta", stats.comparacoes, border=True)
    colunas[2].metric("Falhas de fontes", stats.falhas, border=True)
    colunas[3].metric("Tempo no ar", _formatar_duracao(stats.uptime_s), border=True)

    total_pool = stats.pool_criacoes + stats.pool_reusos
    reuso = stats.pool_reusos / total_pool if total_pool else 0.0
    colunas = st.columns(4)
    colunas[0].metric("Modo concorrente", stats.modo_concorrente, border=True)
    colunas[1].metric("Modo sequencial", stats.modo_sequencial, border=True)
    colunas[2].metric(
        "Reuso do pool de conexões",
        f"{reuso:.0%}",
        help=f"{stats.pool_criacoes} conexões abertas, {stats.pool_reusos} reutilizadas.",
        border=True,
    )
    colunas[3].metric("Threads do executor", stats.max_workers, border=True)
    st.caption(f"Fontes: {', '.join(stats.fontes)}")


def tab_stats(host: str, porta: int) -> None:
    """Aba de estatisticas do agregador, com atualização automática opcional."""
    st.subheader("Estatísticas do agregador")
    colunas = st.columns([1, 3])
    colunas[0].button("Atualizar agora")
    automatico = colunas[1].toggle("Atualizar a cada 2 segundos", value=False)
    if automatico:
        st.fragment(run_every="2s")(_painel_stats)(host, porta)
    else:
        _painel_stats(host, porta)


def barra_lateral() -> tuple[str, int, float, int | None]:
    """Campos de conexão e estado do agregador."""
    with st.sidebar:
        st.header("Conexão")
        host = st.text_input("Host", value="127.0.0.1")
        porta = int(st.number_input("Porta do agregador", value=9106, min_value=1, max_value=65535))
        timeout_s = st.number_input(
            "Prazo de cada consulta (s)",
            value=2.0,
            min_value=0.1,
            max_value=30.0,
            help="Fonte que não responder dentro desse prazo vira falha 'timeout'.",
        )
        fontes = fontes_ativas(host, porta)
        if fontes is None:
            st.error("Agregador offline")
        else:
            st.success(f"Agregador conectado · {fontes} fontes")
    return host, porta, float(timeout_s), fontes


def exigir_agregador(porta: int) -> None:
    """Mostra como subir os serviços e interrompe a página enquanto não houver agregador."""
    st.error(f"Não foi possível falar com o agregador na porta {porta}.")
    st.markdown("Suba as farmácias e o agregador em outro terminal e recarregue esta página:")
    st.code("uv run sd-tema5 demo --manter", language="bash")
    st.caption(
        "A demo informa a porta do agregador (normalmente 9106). "
        "Se subiu os serviços na mão, ajuste a porta na barra lateral."
    )
    st.stop()


def main() -> None:
    """Monta a pagina e as abas do painel."""
    st.set_page_config(page_title="Agregador de Farmácias", page_icon="💊", layout="wide")
    st.title("Agregador de Preços de Farmácias")
    st.caption(
        "Tema 5 - Sistemas Distribuídos | 4 farmácias via sockets TCP | "
        "agregador concorrente com threads"
    )
    host, porta, timeout_s, fontes = barra_lateral()
    if fontes is None:
        exigir_agregador(porta)

    consulta, cesta, stats = st.tabs(["Consulta", "Cesta", "Estatísticas"])
    with consulta:
        tab_consulta(host, porta, timeout_s)
    with cesta:
        tab_cesta(host, porta, timeout_s)
    with stats:
        tab_stats(host, porta)


main()
