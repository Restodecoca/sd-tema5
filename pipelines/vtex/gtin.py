"""Validacao de codigo de barras (GTIN/EAN), usado para casar o produto entre farmacias."""

from __future__ import annotations

_TAMANHOS = (8, 12, 13, 14)
_MENOR_GTIN_PLAUSIVEL = 10**7
"""Abaixo disso o "codigo de barras" e na pratica um numero interno da loja."""


def gtin_valido(codigo: str | None) -> str | None:
    """Devolve ``codigo`` se for um GTIN real (tamanho e digito verificador); senao ``None``."""
    if codigo is None or len(codigo) not in _TAMANHOS or not (codigo.isascii() and codigo.isdigit()):
        return None
    if int(codigo) < _MENOR_GTIN_PLAUSIVEL:
        return None
    soma = sum(int(d) * (3 if i % 2 == 0 else 1) for i, d in enumerate(reversed(codigo[:-1])))
    return codigo if (10 - soma % 10) % 10 == int(codigo[-1]) else None
