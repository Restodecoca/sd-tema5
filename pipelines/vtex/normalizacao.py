"""Quebra nomes e slugs em palavras comparaveis."""

from __future__ import annotations

import re
import unicodedata

_DOSE = re.compile(r"\b(\d+) (mg|mcg|g|ml)\b")


def tokens(texto: str) -> set[str]:
    """``"Dipirona 500 mg"`` e ``"dipirona-500mg"`` geram ``{"dipirona", "500mg"}``."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    limpo = re.sub(r"[^a-z0-9]+", " ", sem_acento.lower())
    return set(_DOSE.sub(r"\1\2", limpo).split())
