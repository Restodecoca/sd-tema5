"""Auxiliares dos testes: fetcher falso e paginas de exemplo no formato VTEX."""

from __future__ import annotations

import json
from typing import Any

from pipelines.vtex.coleta import AcessoBloqueado, ErroColeta, SiteVtex

SITE = SiteVtex(nome="teste", host="loja.exemplo.com.br", porta_padrao=9299)
BASE = SITE.base


class FetcherFalso:
    """Serve paginas de um dicionario; ``Exception`` como valor e levantada."""

    def __init__(self, paginas: dict[str, str | Exception]) -> None:
        self.paginas = paginas
        self.chamadas: list[str] = []

    def baixar(self, url: str) -> str:
        self.chamadas.append(url)
        pagina = self.paginas.get(url)
        if pagina is None:
            raise ErroColeta(f"404 em {url}")
        if isinstance(pagina, Exception):
            raise pagina
        return pagina


def pagina_produto(
    nome: str = "Anador 500mg 4 Comprimidos",
    sku: str = "00007536",
    preco: float | str | None = 5.39,
    disponivel: bool = True,
    vendedor: str = "Farmácias Pague Menos",
) -> str:
    oferta: dict[str, Any] = {
        "@type": "Offer",
        "availability": "http://schema.org/InStock"
        if disponivel
        else "http://schema.org/OutOfStock",
        "seller": {"@type": "Organization", "name": vendedor},
    }
    if preco is not None:
        oferta["price"] = preco
    dados = {
        "@context": "https://schema.org/",
        "@type": "Product",
        "name": nome,
        "brand": {"@type": "Brand", "name": "Sanofi"},
        "image": "https://exemplo/img.jpg",
        "description": "Analgesico.",
        "sku": sku,
        "gtin": sku,
        "offers": {"@type": "AggregateOffer", "offers": [oferta]},
    }
    return (
        "<html><head><script>var x = 1;</script>"
        f'<script type="application/ld+json">{json.dumps(dados)}</script>'
        "</head><body>ok</body></html>"
    )


def sitemap_indice(*shards: str, base: str = BASE) -> str:
    itens = "".join(f"<sitemap><loc>{base}/sitemap/{s}.xml</loc></sitemap>" for s in shards)
    return (
        f'<sitemapindex xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{itens}</sitemapindex>'
    )


def sitemap_urls(*slugs: str, base: str = BASE) -> str:
    itens = "".join(f"<url><loc>{base}/{s}/p</loc></url>" for s in slugs)
    return f'<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">{itens}</urlset>'


__all__ = [
    "BASE",
    "SITE",
    "AcessoBloqueado",
    "FetcherFalso",
    "pagina_produto",
    "sitemap_indice",
    "sitemap_urls",
]
