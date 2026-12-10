import json
from pathlib import Path
from typing import Any

import pytest

from pipelines.drogariaspacheco import SITE
from pipelines.drogariaspacheco.extracao import extrair_produto
from pipelines.vtex.armazenamento import Armazenamento
from pipelines.vtex.coleta import ErroColeta, url_permitida
from pipelines.vtex.pipeline import executar_ciclo
from pipelines.vtex.tests.apoio import FetcherFalso, sitemap_indice, sitemap_urls

URL = f"{SITE.base}/sabonete-em-barra-phebo-toque-de-lavanda-90g/p"


def _sku(preco: int, disponivel: bool = True, codigo: int = 342173) -> dict[str, Any]:
    return {
        "sku": codigo,
        "available": disponivel,
        "bestPrice": preco,
        "listPrice": 559,
        "image": "https://drogariaspacheco.vteximg.com.br/arquivos/ids/1357582/a.png",
        "seller": "Drogarias Pacheco",
    }


def pagina(*skus: dict[str, Any], product_id: int = 342173) -> str:
    """Pagina no formato do VTEX legado (reduzida a partir de uma pagina real)."""
    sku_json = {
        "productId": product_id,
        "name": "Sabonete Em Barra Phebo Toque de Lavanda 90g",
        "available": any(s["available"] for s in skus),
        "skus": list(skus),
    }
    return (
        '<html><head><meta name="description" content="Compre Sabonete &amp; mais" />'
        f"<script>var skuJson_0 = {json.dumps(sku_json)};CATALOG_SDK.set(skuJson_0);"
        'var vtex = {"productEans":["7896512909794"],"productBrandName":"Phebo"};'
        "</script></head><body></body></html>"
    )


def test_configuracao_do_site() -> None:
    assert SITE.host == "www.drogariaspacheco.com.br"
    assert SITE.porta_padrao == 9202
    assert SITE.banco_padrao == "dados/drogariaspacheco.sqlite"


def test_escopo_de_urls() -> None:
    assert url_permitida(URL, SITE)
    assert url_permitida(f"{SITE.base}/sitemap/product-0.xml", SITE)
    assert not url_permitida(f"{SITE.base}/Busca/dipirona", SITE)
    assert not url_permitida("https://www.paguemenos.com.br/x/p", SITE)


def test_extrai_pagina_real() -> None:
    produto = extrair_produto(pagina(_sku(399)), URL)
    assert produto.sku == "342173"
    assert produto.preco_centavos == 399
    assert produto.disponivel is True
    assert produto.marca == "Phebo"
    assert produto.gtin == "7896512909794"
    assert produto.vendedor == "Drogarias Pacheco"
    assert produto.descricao == "Compre Sabonete & mais"


def test_indisponivel_fica_sem_preco() -> None:
    produto = extrair_produto(pagina(_sku(0, disponivel=False)), URL)
    assert produto.preco_centavos is None
    assert produto.disponivel is False


def test_preco_placeholder_do_vtex_legado_vira_sem_preco() -> None:
    # Itens indisponiveis reais chegam com bestPrice = 999987600.
    produto = extrair_produto(pagina(_sku(999_987_600, disponivel=False)), URL)
    assert produto.preco_centavos is None
    assert produto.disponivel is False


def test_varios_skus_usa_o_mais_barato_disponivel() -> None:
    skus = (_sku(500, codigo=1), _sku(300, disponivel=False, codigo=2), _sku(450, codigo=3))
    produto = extrair_produto(pagina(*skus), URL)
    assert produto.preco_centavos == 450
    assert produto.sku == "342173"


@pytest.mark.parametrize(
    "corpo",
    ["<html>sem dados</html>", "<script>var skuJson_0 = {quebrado</script>"],
)
def test_pagina_invalida_levanta_erro(corpo: str) -> None:
    with pytest.raises(ErroColeta):
        extrair_produto(corpo, URL)


def test_ciclo_ponta_a_ponta(tmp_path: Path) -> None:
    fetcher = FetcherFalso(
        {
            f"{SITE.base}/sitemap.xml": sitemap_indice("product-0", base=SITE.base),
            f"{SITE.base}/sitemap/product-0.xml": sitemap_urls(
                "sabonete-em-barra-phebo-toque-de-lavanda-90g", base=SITE.base
            ),
            URL: pagina(_sku(399)),
        }
    )
    banco = Armazenamento(tmp_path / "t.sqlite")
    resumo = executar_ciclo(fetcher, banco, SITE, ttl_horas=0, extrator=extrair_produto)
    assert (resumo.paginas_ok, resumo.precos_novos) == (1, 1)
    assert banco.buscar("phebo")[0]["preco_centavos"] == 399
