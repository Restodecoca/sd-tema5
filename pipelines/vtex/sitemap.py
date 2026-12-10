"""Etapa de descoberta: le o sitemap VTEX e lista URLs de produtos."""

from __future__ import annotations

import re
import xml.etree.ElementTree as ET

from pipelines.vtex.coleta import ErroColeta, Fetcher, SiteVtex, url_permitida

_NS = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
_SHARD_PRODUTO = re.compile(r"/sitemap/product-\d+\.xml$")


def _locs(xml: str) -> list[str]:
    try:
        raiz = ET.fromstring(xml)
    except ET.ParseError as exc:
        raise ErroColeta(f"sitemap invalido: {exc}") from exc
    return [(el.text or "").strip() for el in raiz.iterfind(".//s:loc", _NS) if el.text]


def listar_shards_de_produto(fetcher: Fetcher, site: SiteVtex) -> list[str]:
    """Devolve as URLs ``product-N.xml`` do indice principal, em ordem numerica."""
    urls = [
        u for u in _locs(fetcher.baixar(f"{site.base}/sitemap.xml")) if _SHARD_PRODUTO.search(u)
    ]
    return sorted(urls, key=lambda u: int(re.findall(r"\d+", u)[-1]))


def listar_produtos(fetcher: Fetcher, site: SiteVtex, shard: str) -> list[str]:
    """Devolve as URLs de pagina de produto (``/<slug>/p``) de um shard do sitemap."""
    return [u for u in _locs(fetcher.baixar(shard)) if url_permitida(u, site)]


def descobrir(
    fetcher: Fetcher, site: SiteVtex, shards: int = 1, limite: int | None = None
) -> list[str]:
    """Descobre ate ``limite`` URLs de produto, lendo no maximo ``shards`` shards."""
    encontradas: list[str] = []
    vistas: set[str] = set()
    for shard in listar_shards_de_produto(fetcher, site)[:shards]:
        for url in listar_produtos(fetcher, site, shard):
            if url not in vistas:
                vistas.add(url)
                encontradas.append(url)
        if limite is not None and len(encontradas) >= limite:
            break
    return encontradas if limite is None else encontradas[:limite]
