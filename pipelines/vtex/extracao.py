"""Etapa de extracao e normalizacao: JSON-LD (schema.org/Product) -> ``ProdutoColetado``."""

from __future__ import annotations

import json
import re
from decimal import ROUND_HALF_UP, Decimal, InvalidOperation
from typing import Any, cast

from pipelines.vtex.coleta import ErroColeta
from pipelines.vtex.gtin import gtin_valido
from pipelines.vtex.modelos import ProdutoColetado

_JSON_LD = re.compile(
    r'<script[^>]+type="application/ld\+json"[^>]*>(.*?)</script>', re.DOTALL | re.IGNORECASE
)


def _blocos_json_ld(html: str) -> list[Any]:
    blocos: list[Any] = []
    for casado in _JSON_LD.finditer(html):
        try:
            blocos.append(json.loads(casado.group(1)))
        except json.JSONDecodeError:
            continue
    return blocos


def _achatar(no: Any) -> list[dict[str, Any]]:
    """Expande listas e ``@graph`` para uma lista plana de objetos."""
    if isinstance(no, list):
        filhos: list[Any] = no  # pyright: ignore[reportUnknownVariableType]
        return [item for filho in filhos for item in _achatar(filho)]
    if isinstance(no, dict):
        objeto = cast("dict[str, Any]", no)
        graph = objeto.get("@graph")
        return [objeto, *_achatar(graph)] if graph is not None else [objeto]
    return []


def _eh_produto(objeto: dict[str, Any]) -> bool:
    tipo = objeto.get("@type")
    return tipo == "Product" or (isinstance(tipo, list) and "Product" in tipo)


def preco_para_centavos(valor: Any) -> int | None:
    """Converte 5.39 / "5.39" para 539 sem erro de ponto flutuante; invalido vira ``None``."""
    if valor is None or isinstance(valor, bool):
        return None
    try:
        decimal = Decimal(str(valor))
    except InvalidOperation:
        return None
    if not decimal.is_finite() or decimal < 0:
        return None
    return int((decimal * 100).quantize(Decimal(1), rounding=ROUND_HALF_UP))


def _texto(valor: Any) -> str | None:
    if isinstance(valor, str) and valor.strip():
        return valor.strip()
    return None


def _nome_de(valor: Any) -> str | None:
    if isinstance(valor, dict):
        mapa = cast("dict[str, Any]", valor)
        return _texto(mapa.get("name"))
    return _texto(valor)


def _ofertas(produto: dict[str, Any]) -> list[dict[str, Any]]:
    bruto = produto.get("offers")
    if isinstance(bruto, list):
        internas_lista: list[Any] = bruto  # pyright: ignore[reportUnknownVariableType]
        return [o for no in internas_lista for o in _achatar(no)]
    if isinstance(bruto, dict):
        agregada = cast("dict[str, Any]", bruto)
        internas = agregada.get("offers")
        if internas is not None:
            return _achatar(internas)
        return [agregada]
    return []


def _ean_da_pagina(html: str, item: str) -> str | None:
    """EAN que o estado da pagina VTEX IO associa ao item (nao a outros produtos nela)."""
    texto = html.replace('\\"', '"')
    padrao = rf'"(?:itemId|skuId)":"{re.escape(item)}"[^{{}}]*?"ean":"(\d+)"'
    for casado in re.finditer(padrao, texto):
        if ean := gtin_valido(casado.group(1)):
            return ean
    return None


def extrair_produto(html: str, url: str) -> ProdutoColetado:
    """Extrai o produto da pagina; levanta ``ErroColeta`` se nao houver dados utilizaveis."""
    produtos = [o for bloco in _blocos_json_ld(html) for o in _achatar(bloco) if _eh_produto(o)]
    if not produtos:
        raise ErroColeta(f"sem JSON-LD de produto em {url}")
    produto = produtos[0]

    nome = _texto(produto.get("name"))
    sku = _texto(produto.get("sku")) or _texto(produto.get("mpn"))
    if nome is None or sku is None:
        raise ErroColeta(f"produto sem nome ou sku em {url}")

    ofertas = _ofertas(produto)
    disponiveis = [o for o in ofertas if str(o.get("availability", "")).endswith("InStock")]
    candidatas = disponiveis or ofertas
    com_preco = [(preco_para_centavos(o.get("price")), o) for o in candidatas]
    validas = [(preco, o) for preco, o in com_preco if preco is not None]
    preco, oferta = min(validas, key=lambda par: par[0]) if validas else (None, {})

    imagem: Any = produto.get("image")
    if isinstance(imagem, list):
        lista: list[Any] = imagem  # pyright: ignore[reportUnknownVariableType]
        imagem = lista[0] if lista else None
    # O itemId do VTEX e o sku sem zeros a esquerda; ``mpn`` e o id do produto, que nem
    # sempre coincide, por isso fica como segunda opcao.
    itens = (sku.lstrip("0"), _texto(produto.get("mpn")))
    ean = next((e for item in itens if item and (e := _ean_da_pagina(html, item))), None)
    gtin = ean or gtin_valido(
        _texto(produto.get("gtin")) or _texto(produto.get("gtin13"))
    )
    return ProdutoColetado(
        sku=sku,
        nome=nome,
        url=url,
        marca=_nome_de(produto.get("brand")),
        gtin=gtin,
        imagem=_texto(imagem),
        descricao=_texto(produto.get("description")),
        preco_centavos=preco,
        disponivel=bool(disponiveis),
        vendedor=_nome_de(oferta.get("seller")),
    )
