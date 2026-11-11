from pathlib import Path

import pytest

from sd_tema5.cliente import ClienteAgregador
from sd_tema5.estatistica import (
    calcular_estatisticas,
    formatar_tabela_markdown,
)
from sd_tema5.experimentos import (
    HOST,
    LATENCIA_FALHA_MS,
    cenario_em_processos,
    consulta_com_queda,
)
from sd_tema5.graficos import gerar_graficos, gerar_graficos_extras


def test_estatisticas_basicas() -> None:
    stats = calcular_estatisticas([1.0, 2.0, 3.0, 4.0])
    assert stats.n == 4
    assert stats.minimo_ms == 1.0
    assert stats.maximo_ms == 4.0
    assert stats.media_ms == 2.5
    assert stats.mediana_ms == 2.5
    assert stats.p95_ms == 4.0
    assert stats.desvio_ms > 0


def test_estatisticas_de_um_valor() -> None:
    stats = calcular_estatisticas([10.0])
    assert stats.media_ms == 10.0
    assert stats.mediana_ms == 10.0
    assert stats.p95_ms == 10.0
    assert stats.desvio_ms == 0.0


def test_estatisticas_lista_vazia_falha() -> None:
    with pytest.raises(ValueError):
        calcular_estatisticas([])


def test_formatar_tabela_markdown() -> None:
    tabela = formatar_tabela_markdown(
        ["Modo", "Tempo (ms)"],
        [["Sequencial", "10.5"], ["Concorrente", "3.2"]],
    )
    assert "| Modo | Tempo (ms) |" in tabela
    assert "| --- | --- |" in tabela
    assert "| Sequencial | 10.5 |" in tabela


def test_fonte_morta_durante_a_consulta_gera_resultado_parcial(tmp_path: Path) -> None:
    with (
        cenario_em_processos(
            tmp_path, tmp_path / "logs", "queda", latencia_ms=LATENCIA_FALHA_MS
        ) as servicos,
        ClienteAgregador(HOST, servicos.porta_agregador, timeout_s=10.0) as cliente,
    ):
        resposta = consulta_com_queda(cliente, servicos, "d")

        assert len(resposta.resultados) == 3
        assert [falha.tipo for falha in resposta.falhas] == ["conexao"]
        assert {falha.fonte for falha in resposta.falhas} == {"Drogaria Bem-Estar"}
        # A queda e percebida quando o socket fecha, antes de as demais fontes
        # (que levam LATENCIA_FALHA_MS) responderem, e nao por timeout.
        tempo_da_fonte_morta = next(fonte.tempo_ms for fonte in resposta.por_fonte if not fonte.ok)
        assert tempo_da_fonte_morta < LATENCIA_FALHA_MS * 0.75

        servicos.reiniciar_farmacia("d")
        recuperada = cliente.consultar("dipirona", modo="concorrente", timeout_s=5.0)
        assert len(recuperada.resultados) == 4
        assert recuperada.falhas == []


def test_ic95_usa_t_de_student_para_amostras_pequenas() -> None:
    # t(3 gl, 95%) = 3,182; desvio = 1,2910; n = 4 -> 3,182 * 1,2910 / 2
    stats = calcular_estatisticas([1.0, 2.0, 3.0, 4.0])
    assert stats.ic95_ms == pytest.approx(2.054, abs=0.01)
    assert calcular_estatisticas([5.0]).ic95_ms == 0.0
    # A partir de 31 amostras aproxima por 1,96
    grande = calcular_estatisticas([float(i % 7) for i in range(100)])
    assert grande.ic95_ms == pytest.approx(1.96 * grande.desvio_ms / 10, rel=1e-6)


def test_graficos_do_relatorio_sao_gerados(tmp_path: Path) -> None:
    caminhos = gerar_graficos(
        [(0.0, 0.5, 0.4), (50.0, 200.0, 50.5)],
        [(1, 19.5, 0.2), (16, 290.0, 5.0)],
        tmp_path,
    )
    caminhos += gerar_graficos_extras(
        (560.0, 7.0, 301.0, 3.0, 560.0, 300.0),
        [(4, 19.8, 0.1, 20.0), (64, 290.0, 7.0, 320.0)],
        [("Fonte lenta", 201.0, 202.0), ("Referência", None, 400.0)],
        tmp_path,
    )
    assert len(caminhos) == 6
    assert all(caminho.exists() and caminho.stat().st_size > 1000 for caminho in caminhos)
