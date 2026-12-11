"""Extracao especifica das Drogarias Pacheco.

O site usa o VTEX legado: as paginas de produto nao trazem JSON-LD. Os dados vem de:

- ``var skuJson_0 = {...}``: nome, disponibilidade e, por SKU, ``bestPrice`` (centavos),
  imagem e vendedor;
- ``"productEans":[...]`` e ``"productBrandName":"..."`` (dados da pagina);
- ``<meta name="description">``.
"""

from __future__ import annotations

import html
import json
import re
from typing import Any, cast

from pipelines.vtex.coleta import ErroColeta
from pipelines.vtex.gtin import gtin_valido
from pipelines.vtex.modelos import ProdutoColetado

_SKU_JSON = "var skuJson_0 = "
# O VTEX legado usa 999987600 (R$ 9.999.876,00) como "sem preco" em itens indisponiveis.
# Qualquer valor a partir de R$ 100.000,00 e tratado como placeholder.
PRECO_MAXIMO_PLAUSIVEL_CENTAVOS = 10_000_000
_EANS = re.compile(r'"productEans"\s*:\s*(\[[^\]]*\])')
_MARCA = re.compile(r'"productBrandName"\s*:\s*("(?:[^"\\]|\\.)*")')
_DESCRICAO = re.compile(r'<meta\s+name="description"\s+content="([^"]*)"', re.IGNORECASE)


def _objeto_sku_json(pagina: str, url: str) -> dict[str, Any]:
    inicio = pagina.find(_SKU_JSON)
    if inicio < 0:
        raise ErroColeta(f"sem skuJson em {url}")
    try:
        dados, _ = json.JSONDecoder().raw_decode(pagina, inicio + len(_SKU_JSON))
    except json.JSONDecodeError as exc:
        raise ErroColeta(f"skuJson invalido em {url}: {exc}") from exc
    if not isinstance(dados, dict):
        raise ErroColeta(f"skuJson inesperado em {url}")
    return cast("dict[str, Any]", dados)


def _centavos(valor: Any) -> int | None:
    """``bestPrice`` ja vem em centavos (int); invalido ou placeholder vira ``None``."""
    if isinstance(valor, bool) or not isinstance(valor, int):
        return None
    if valor < 0 or valor >= PRECO_MAXIMO_PLAUSIVEL_CENTAVOS:
        return None
    return valor


def _texto(valor: Any) -> str | None:
    if isinstance(valor, str) and valor.strip():
        return valor.strip()
    return None


def _json_do_trecho(padrao: re.Pattern[str], pagina: str) -> Any:
    achado = padrao.search(pagina)
    if achado is None:
        return None
    try:
        return json.loads(achado.group(1))
    except json.JSONDecodeError:
        return None


def extrair_produto(pagina: str, url: str) -> ProdutoColetado:
    """Extrai o produto de uma pagina das Drogarias Pacheco; ``ErroColeta`` se invalida."""
    dados = _objeto_sku_json(pagina, url)
    nome = _texto(dados.get("name"))
    product_id = dados.get("productId")
    if nome is None or product_id is None:
        raise ErroColeta(f"produto sem nome ou id em {url}")

    skus: list[dict[str, Any]] = [s for s in dados.get("skus", []) if isinstance(s, dict)]
    disponiveis = [s for s in skus if s.get("available") is True]
    candidatas = disponiveis or skus
    com_preco = [(_centavos(s.get("bestPrice")), s) for s in candidatas]
    validas = [(preco, s) for preco, s in com_preco if preco is not None and preco > 0]
    preco, sku = min(validas, key=lambda par: par[0]) if validas else (None, {})

    eans: Any = _json_do_trecho(_EANS, pagina)
    gtin = gtin_valido(_texto(eans[0])) if isinstance(eans, list) and eans else None
    marca: Any = _json_do_trecho(_MARCA, pagina)
    descricao = _DESCRICAO.search(pagina)
    return ProdutoColetado(
        sku=str(product_id),
        nome=nome,
        url=url,
        marca=_texto(marca),
        gtin=gtin,
        imagem=_texto(sku.get("image")),
        descricao=_texto(html.unescape(descricao.group(1))) if descricao else None,
        preco_centavos=preco,
        disponivel=bool(disponiveis) and preco is not None,
        vendedor=_texto(sku.get("seller")),
    )
