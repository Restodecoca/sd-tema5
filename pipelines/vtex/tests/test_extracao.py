from __future__ import annotations

import pytest

from pipelines.vtex.coleta import ErroColeta, url_permitida
from pipelines.vtex.extracao import extrair_produto, preco_para_centavos
from pipelines.vtex.tests.apoio import BASE, SITE, pagina_produto


def test_extrai_campos_do_json_ld() -> None:
    produto = extrair_produto(pagina_produto(), f"{BASE}/anador/p")
    assert produto.sku == "00007536"
    assert produto.nome == "Anador 500mg 4 Comprimidos"
    assert produto.marca == "Sanofi"
    assert produto.preco_centavos == 539
    assert produto.disponivel is True
    assert produto.vendedor == "Farmácias Pague Menos"


def test_produto_indisponivel_sem_preco() -> None:
    produto = extrair_produto(pagina_produto(preco=None, disponivel=False), f"{BASE}/x/p")
    assert produto.preco_centavos is None
    assert produto.disponivel is False


def test_pagina_sem_json_ld_levanta_erro() -> None:
    with pytest.raises(ErroColeta):
        extrair_produto("<html><body>nada</body></html>", f"{BASE}/x/p")


@pytest.mark.parametrize(
    ("valor", "esperado"),
    [
        (5.39, 539),
        ("5.39", 539),
        (19.9, 1990),
        (0, 0),
        (1.005, 101),
        (None, None),
        ("abc", None),
        (-1, None),
        (True, None),
    ],
)
def test_preco_para_centavos(valor: object, esperado: int | None) -> None:
    assert preco_para_centavos(valor) == esperado


@pytest.mark.parametrize(
    ("url", "esperado"),
    [
        (f"{BASE}/anador-500mg/p", True),
        (f"{BASE}/sitemap.xml", True),
        (f"{BASE}/sitemap/product-3.xml", True),
        (f"{BASE}/busca/dipirona", False),
        (f"{BASE}/anador/p?_q=x", False),
        (f"{BASE}/dipirona?map=ft", False),
        ("http://www.paguemenos.com.br/anador/p", False),
        ("https://outro.com/anador/p", False),
        ("https://www.paguemenos.com.br/anador/p", False),
    ],
)
def test_url_permitida(url: str, esperado: bool) -> None:
    assert url_permitida(url, SITE) is esperado
