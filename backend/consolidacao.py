"""Junta as ofertas das farmacias pelo codigo de barras (GTIN)."""

from __future__ import annotations

from typing import Any

from backend.consulta import Item, Resultado


def consolidar(resultados: list[Resultado]) -> list[dict[str, Any]]:
    """Um produto por GTIN, com uma oferta por farmacia.

    Itens sem GTIN ficam sozinhos: nome parecido nao garante o mesmo produto.
    A ordem e: com preco antes, em mais farmacias antes, mais barato antes.
    """
    grupos: dict[str, dict[str, tuple[Resultado, Item]]] = {}
    for resultado in resultados:
        for item in resultado.itens:
            chave = item.gtin or f"{resultado.servico.id}:{item.sku}"
            ofertas = grupos.setdefault(chave, {})
            atual = ofertas.get(resultado.servico.id)
            # A mesma loja pode ter duas paginas do produto: fica a de melhor oferta.
            if atual is None or _ordem(item) < _ordem(atual[1]):
                ofertas[resultado.servico.id] = (resultado, item)
    produtos = [_produto(ofertas) for ofertas in grupos.values()]
    produtos.sort(
        key=lambda p: (
            p["menor_preco"] is None,
            -len(p["ofertas"]),
            p["menor_preco"] or 0.0,
            p["nome"],
        )
    )
    return produtos


def _ordem(item: Item) -> tuple[bool, bool, int]:
    """Disponivel e com preco primeiro; depois o mais barato."""
    return (not item.disponivel, item.preco_centavos is None, item.preco_centavos or 0)


def _produto(ofertas: dict[str, tuple[Resultado, Item]]) -> dict[str, Any]:
    itens = [item for _, item in ofertas.values()]
    # So conta para o menor preco o que da para comprar.
    precos = [i.preco_centavos for i in itens if i.disponivel and i.preco_centavos is not None]
    return {
        "gtin": itens[0].gtin,
        "nome": itens[0].nome,
        "marca": next((i.marca for i in itens if i.marca), None),
        "imagem": next((i.imagem for i in itens if i.imagem), None),
        "menor_preco": min(precos) / 100 if precos else None,
        "economia": (max(precos) - min(precos)) / 100 if len(precos) > 1 else 0.0,
        "ofertas": [
            {
                "servico": resultado.servico.id,
                "farmacia": resultado.servico.nome,
                "sku": item.sku,
                "nome": item.nome,
                "preco": None if item.preco_centavos is None else item.preco_centavos / 100,
                "disponivel": item.disponivel,
                "url": item.url,
                "coletado_em": item.coletado_em,
            }
            for resultado, item in sorted(ofertas.values(), key=lambda par: _ordem(par[1]))
        ],
    }
