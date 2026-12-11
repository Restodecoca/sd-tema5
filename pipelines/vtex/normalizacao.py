"""Normaliza nomes e slugs para compara-los."""

from __future__ import annotations

import re
import unicodedata

_DOSE = re.compile(r"\b(\d+) (mg|mcg|g|ml)\b")


def simplificar(texto: str) -> str:
    """Sem caixa, acentos e pontuacao; dose junta: ``"Dipirona 500 mg"`` -> ``"dipirona 500mg"``."""
    sem_acento = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode()
    limpo = re.sub(r"[^a-z0-9]+", " ", sem_acento.lower()).strip()
    return _DOSE.sub(r"\1\2", limpo)


def tokens(texto: str) -> set[str]:
    """``"Dipirona 500 mg"`` e ``"dipirona-500mg"`` geram ``{"dipirona", "500mg"}``."""
    return set(simplificar(texto).split())
