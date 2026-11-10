"""Normalizacao de texto usada na busca de produtos."""

from __future__ import annotations

import unicodedata


def normalizar(texto: str) -> str:
    """Converte para minusculas, remove acentos e compacta espacos.

    O resultado e usado como chave de busca, portanto nao depende de
    capitalizacao ou acentuacao digitada pelo usuario.
    """
    decomposto = unicodedata.normalize("NFKD", texto)
    sem_acento = "".join(
        caractere for caractere in decomposto if not unicodedata.combining(caractere)
    )
    return " ".join(sem_acento.casefold().split())
