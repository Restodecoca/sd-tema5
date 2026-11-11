"""Frontend opcional em Streamlit para demonstrar o agregador.

A interface nao e obrigatoria pelo enunciado; ela consome o mesmo protocolo TCP
do cliente de linha de comando. Execute com:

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

from sd_tema5.cliente import ClienteAgregador, ErroAgregador, analisar_produto
from sd_tema5.dados import CESTA_DEMO
from sd_tema5.mensagens import (
    Criterio,
    RespostaConsulta,
    RespostaStats,
)
from sd_tema5.protocolo import ErroProtocolo

CATEGORIAS = ("todas", "medicamentos", "saude", "higiene")
CRITERIOS = ("preco", "nome", "estoque")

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


def moeda(centavos: int) -> str:
    """Formata centavos como moeda brasileira."""
    reais, resto = divmod(centavos, 100)
    return f"R$ {reais:,}".replace(",", ".") + f",{resto:02d}"


def conectar(host: str, porta: int) -> ClienteAgregador:
    """Abre uma conexao com o agregador usando os parametros da barra lateral."""
    return ClienteAgregador(host, porta, timeout_s=8.0)


def metricas(resposta: RespostaConsulta) -> None:
    """Mostra os tempos e o ganho da consulta."""
    total = resposta.tempos.total_ms
    sequencial = resposta.tempos.sequencial_equivalente_ms
    ganho = sequencial / total if total > 0 else 0.0
    colunas = st.columns(3)
    colunas[0].metric("Tempo total", f"{total:.1f} ms")
    colunas[1].metric("Soma sequencial", f"{sequencial:.1f} ms")
    colunas[2].metric("Ganho da concorrência", f"{ganho:.1f}x")


def avisos(resposta: RespostaConsulta) -> None:
    """Exibe falhas parciais e o melhor preço."""
    if resposta.falhas:
        for falha in resposta.falhas:
            st.warning(f"Fonte indisponível: {falha.fonte} ({falha.tipo}) - {falha.erro}")
    if resposta.melhor is not None:
        st.success(
            f"Menor preço: {moeda(resposta.melhor.preco_centavos)} em "
            f"{resposta.melhor.fonte} ({resposta.melhor.nome})"
        )


def tab_consulta(host: str, porta: int) -> None:
    """Aba de consulta de um unico produto."""
    st.subheader("Consultar preço de um produto")
    with st.form("form_consulta"):
        produto = st.text_input("Produto", value="dipirona")
        modo = st.radio("Modo", ["concorrente", "sequencial"], horizontal=True)
        colunas = st.columns(3)
        ordenar = colunas[0].selectbox("Ordenar por", CRITERIOS)
        categoria = colunas[1].selectbox("Categoria", CATEGORIAS)
        em_estoque = colunas[2].checkbox("Somente com estoque")
        enviar = st.form_submit_button("Consultar")
    if enviar:
        try:
            with conectar(host, porta) as cliente:
                st.session_state["consulta"] = cliente.consultar(
                    produto,
                    modo=modo,
                    ordenar=cast("Criterio", ordenar),
                    categoria=None if categoria in (None, "todas") else categoria,
                    somente_estoque=em_estoque,
                )
        except (OSError, ErroAgregador, ErroProtocolo) as exc:
            st.error(f"Falha na consulta: {exc}")
    resposta = st.session_state.get("consulta")
    if not isinstance(resposta, RespostaConsulta):
        st.info("Informe um produto e clique em Consultar.")
        return
    metricas(resposta)
    avisos(resposta)
    linhas = [
        {
            "Fonte": item.fonte,
            "Produto": item.nome,
            "Preço": moeda(item.preco_centavos),
            "Estoque": item.estoque,
        }
        for item in resposta.resultados
    ]
    st.dataframe(linhas, width="stretch", hide_index=True)
    with st.expander("Resposta JSON"):
        st.json(resposta.model_dump(mode="json"))


def tab_cesta(host: str, porta: int) -> None:
    """Aba de comparação de uma cesta de produtos."""
    st.subheader("Comparar uma cesta")
    with st.form("form_cesta"):
        texto = st.text_input(
            "Itens (produto ou produto:quantidade, separados por vírgula)",
            value=", ".join(CESTA_DEMO),
            help="Exemplos de produtos: " + ", ".join(PRODUTOS_CESTA),
        )
        modo = st.radio("Modo", ["concorrente", "sequencial"], horizontal=True, key="modo_cesta")
        enviar = st.form_submit_button("Comparar")
    if enviar:
        try:
            itens = [analisar_produto(item) for item in texto.split(",") if item.strip()]
        except ValueError as exc:
            st.warning(str(exc))
            itens = []
        if not itens:
            st.warning("Informe pelo menos um item válido.")
        else:
            try:
                with conectar(host, porta) as cliente:
                    st.session_state["cesta"] = cliente.comparar(
                        [nome for nome, _ in itens],
                        modo=modo,
                        quantidades=[quantidade for _, quantidade in itens],
                    )
            except (OSError, ErroAgregador, ErroProtocolo) as exc:
                st.error(f"Falha na comparação: {exc}")
    resposta = st.session_state.get("cesta")
    if not isinstance(resposta, RespostaConsulta):
        st.info("Selecione os produtos e clique em Comparar.")
        return
    metricas(resposta)
    avisos(resposta)
    if resposta.ranking:
        st.markdown("**Ranking por custo total**")
        ranking = [
            {
                "Fonte": item.fonte,
                "Total": moeda(item.total_centavos),
                "Completo": "sim" if item.completo else "nao",
                "Faltantes": ", ".join(item.itens_faltantes) or "-",
            }
            for item in resposta.ranking
        ]
        st.dataframe(ranking, width="stretch", hide_index=True)
        st.bar_chart(
            {
                "Fonte": [item.fonte for item in resposta.ranking],
                "Total (centavos)": [item.total_centavos for item in resposta.ranking],
            },
            x="Fonte",
            y="Total (centavos)",
        )
    if resposta.melhor_por_item:
        st.markdown("**Melhor opcao por item**")
        melhores = [
            {
                "Item": item.consulta,
                "Qtd": item.quantidade,
                "Fonte": item.fonte,
                "Produto": item.nome,
                "Preço unit.": moeda(item.preco_centavos),
            }
            for item in resposta.melhor_por_item
        ]
        st.dataframe(melhores, width="stretch", hide_index=True)
    with st.expander("Resposta JSON"):
        st.json(resposta.model_dump(mode="json"))


def tab_stats(host: str, porta: int, timeout_s: float) -> None:
    """Aba de estatisticas do agregador."""
    del timeout_s
    st.subheader("Estatísticas do agregador")
    if st.button("Atualizar estatisticas"):
        try:
            with conectar(host, porta) as cliente:
                st.session_state["stats"] = cliente.stats()
        except (OSError, ErroAgregador, ErroProtocolo) as exc:
            st.error(f"Falha ao obter estatísticas: {exc}")
    stats = st.session_state.get("stats")
    if isinstance(stats, RespostaStats):
        colunas = st.columns(4)
        colunas[0].metric("Consultas", stats.consultas, border=True)
        colunas[1].metric("Comparacoes", stats.comparacoes, border=True)
        colunas[2].metric("Falhas de fontes", stats.falhas, border=True)
        colunas[3].metric("Uptime", f"{stats.uptime_s:.1f} s", border=True)
        st.write(
            f"Pool: {stats.pool_criacoes} conexoes criadas, "
            f"{stats.pool_reusos} reutilizadas; ate {stats.max_workers} threads."
        )
        st.write(f"Fontes: {', '.join(stats.fontes)}")
    else:
        st.info("Clique em Atualizar estatisticas.")


def main() -> None:
    """Monta a pagina e as abas do painel."""
    st.set_page_config(
        page_title="Agregador de Farmácias",
        layout="wide",
    )
    st.title("Agregador de Preços de Farmácias")
    st.caption(
        "Tema 5 - Sistemas Distribuídos | 4 farmácias via sockets TCP | "
        "agregador concorrente com threads"
    )

    with st.sidebar:
        st.header("Conexão")
        host = st.text_input("Host", value="127.0.0.1")
        porta = st.number_input("Porta do agregador", value=9106, min_value=1, max_value=65535)
        timeout_s = st.number_input("Timeout (s)", value=2.0, min_value=0.1, max_value=30.0)
        if st.button("Testar conexão"):
            try:
                with conectar(host, int(porta)) as cliente:
                    ping = cliente.ping()
                st.success(f"Agregador OK: {ping.fontes} fontes")
            except (OSError, ErroAgregador, ErroProtocolo) as exc:
                st.error(f"Sem conexão: {exc}")
        st.divider()
        st.markdown("Para subir os servicos:\n\n```bash\nuv run sd-tema5 demo --manter\n```")

    consulta, cesta, stats = st.tabs(["Consulta", "Cesta", "Estatísticas"])
    with consulta:
        tab_consulta(host, int(porta))
    with cesta:
        tab_cesta(host, int(porta))
    with stats:
        tab_stats(host, int(porta), timeout_s)


main()
