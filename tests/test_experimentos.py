import pytest

from sd_tema5.estatistica import (
    calcular_estatisticas,
    formatar_tabela_markdown,
)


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
