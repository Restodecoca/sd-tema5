import json
from pathlib import Path

from pipelines.venancio import SITE
from pipelines.vtex.armazenamento import Armazenamento
from pipelines.vtex.coleta import url_permitida
from pipelines.vtex.extracao import extrair_produto
from pipelines.vtex.pipeline import executar_ciclo
from pipelines.vtex.tests.apoio import FetcherFalso, sitemap_indice, sitemap_urls

# JSON-LD real (reduzido) de uma pagina de produto de www.drogariavenancio.com.br.
# Diferente das outras lojas VTEX IO, ``offers`` e um ``Offer`` unico.
JSON_LD = {
    "@context": "https://schema.org/",
    "@type": "Product",
    "name": "Ablok 25mg Biolab 30 Comprimidos",
    "brand": {"@type": "Brand", "name": "BIOLAB"},
    "image": ["https://drogariavenancio.vtexassets.com/arquivos/ids/12064537/medicamento.jpg"],
    "sku": "16",
    "gtin": "7896241221853",
    "offers": {
        "@type": "Offer",
        "price": 8.09,
        "priceCurrency": "BRL",
        "availability": "https://schema.org/InStock",
        "seller": {"@type": "Organization", "name": "Drogaria Venancio"},
    },
}
PAGINA = f'<html><script type="application/ld+json">{json.dumps(JSON_LD)}</script></html>'
URL = f"{SITE.base}/ablok-25mg-biolab-30-comprimidos/p"


def test_configuracao_do_site() -> None:
    assert SITE.host == "www.drogariavenancio.com.br"
    assert SITE.porta_padrao == 9203
    assert SITE.banco_padrao == "dados/venancio.sqlite"
    assert "venancio" in SITE.user_agent


def test_escopo_de_urls_e_o_do_proprio_dominio() -> None:
    assert url_permitida(URL, SITE)
    assert not url_permitida(f"{SITE.base}/Busca/dipirona", SITE)
    assert not url_permitida("https://www.paguemenos.com.br/ablok/p", SITE)


def test_extrai_pagina_real() -> None:
    produto = extrair_produto(PAGINA, URL)
    assert (produto.sku, produto.preco_centavos, produto.disponivel) == ("16", 809, True)
    assert produto.gtin == "7896241221853"
    assert produto.vendedor == "Drogaria Venancio"


def test_ciclo_ponta_a_ponta(tmp_path: Path) -> None:
    fetcher = FetcherFalso(
        {
            f"{SITE.base}/sitemap.xml": sitemap_indice("product-0", "product-1", base=SITE.base),
            f"{SITE.base}/sitemap/product-0.xml": sitemap_urls(
                "ablok-25mg-biolab-30-comprimidos", base=SITE.base
            ),
            URL: PAGINA,
        }
    )
    banco = Armazenamento(tmp_path / "t.sqlite")
    resumo = executar_ciclo(fetcher, banco, SITE, ttl_horas=0)
    assert (resumo.paginas_ok, resumo.precos_novos) == (1, 1)
    assert banco.buscar("ablok")[0]["preco_centavos"] == 809
