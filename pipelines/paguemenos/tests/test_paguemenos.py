import json
from pathlib import Path

from pipelines.paguemenos import SITE
from pipelines.vtex.armazenamento import Armazenamento
from pipelines.vtex.coleta import url_permitida
from pipelines.vtex.extracao import extrair_produto
from pipelines.vtex.pipeline import executar_ciclo
from pipelines.vtex.tests.apoio import FetcherFalso, sitemap_indice, sitemap_urls

# JSON-LD real (reduzido) de uma pagina de produto de www.paguemenos.com.br.
JSON_LD = {
    "@context": "https://schema.org/",
    "@type": "Product",
    "name": "Anador 500mg 4 Comprimidos",
    "brand": {"@type": "Brand", "name": "Sanofi"},
    "mpn": "7536",
    "sku": "00007536",
    "offers": {
        "@type": "AggregateOffer",
        "lowPrice": 5.39,
        "offers": [
            {
                "@type": "Offer",
                "price": 5.39,
                "availability": "http://schema.org/InStock",
                "seller": {"@type": "Organization", "name": "Farmácias Pague Menos"},
            }
        ],
    },
    "gtin": "00007536",
}
PAGINA = f'<html><script type="application/ld+json">{json.dumps(JSON_LD)}</script></html>'
URL = f"{SITE.base}/anador-500mg-envelope-com-4-comprimidos/p"


def test_configuracao_do_site() -> None:
    assert SITE.host == "www.paguemenos.com.br"
    assert SITE.porta_padrao == 9200
    assert SITE.banco_padrao == "dados/paguemenos.sqlite"
    assert "paguemenos" in SITE.user_agent


def test_escopo_de_urls_e_o_do_proprio_dominio() -> None:
    assert url_permitida(URL, SITE)
    assert not url_permitida(f"{SITE.base}/busca/dipirona", SITE)
    assert not url_permitida("https://www.extrafarma.com.br/anador/p", SITE)


def test_extrai_pagina_real() -> None:
    produto = extrair_produto(PAGINA, URL)
    assert (produto.sku, produto.preco_centavos, produto.disponivel) == ("00007536", 539, True)
    assert produto.vendedor == "Farmácias Pague Menos"


def test_ciclo_ponta_a_ponta(tmp_path: Path) -> None:
    fetcher = FetcherFalso(
        {
            f"{SITE.base}/sitemap.xml": sitemap_indice("product-0", "product-1", base=SITE.base),
            f"{SITE.base}/sitemap/product-0.xml": sitemap_urls(
                "anador-500mg-envelope-com-4-comprimidos", base=SITE.base
            ),
            URL: PAGINA,
        }
    )
    banco = Armazenamento(tmp_path / "t.sqlite")
    resumo = executar_ciclo(fetcher, banco, SITE, ttl_horas=0)
    assert (resumo.paginas_ok, resumo.precos_novos) == (1, 1)
    assert banco.buscar("anador")[0]["preco_centavos"] == 539
