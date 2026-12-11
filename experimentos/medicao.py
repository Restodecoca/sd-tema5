"""Gerador de carga e resumos: as buscas sao feitas como um cliente HTTP qualquer."""

from __future__ import annotations

import time
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Any

import httpx2

from sd_tema5.estatistica import calcular_estatisticas


@dataclass(slots=True)
class Busca:
    """Uma busca ao backend, vista pelo cliente."""

    termo: str
    inicio_s: float
    cliente_ms: float
    http: int | None
    corpo: dict[str, Any] | None
    erro: str | None = None

    @property
    def status(self) -> str:
        """``completo``, ``parcial``, ``indisponivel`` ou ``erro`` (sem resposta utilizavel)."""
        return str(self.corpo["status"]) if self.corpo else "erro"


def novo_cliente() -> httpx2.AsyncClient:
    """Cliente com folga de conexoes para simular muitos usuarios."""
    limites = httpx2.Limits(max_connections=1000, max_keepalive_connections=200)
    return httpx2.AsyncClient(trust_env=False, timeout=60.0, limits=limites)


async def buscar(cliente: httpx2.AsyncClient, base: str, termo: str, t0: float) -> Busca:
    """Faz ``GET /api/busca``; ``t0`` e a origem (perf_counter) do relogio do experimento."""
    inicio = time.perf_counter()
    try:
        resposta = await cliente.get(f"{base}/api/busca", params={"nome": termo})
        corpo: dict[str, Any] | None = resposta.json()
        if not isinstance(corpo, dict) or "servicos" not in corpo:
            corpo = None
        return Busca(termo, inicio - t0, _ms(inicio), resposta.status_code, corpo)
    except (httpx2.HTTPError, ValueError) as exc:
        return Busca(termo, inicio - t0, _ms(inicio), None, None, f"{type(exc).__name__}: {exc}")


def _ms(inicio: float) -> float:
    return (time.perf_counter() - inicio) * 1000


def como_registro(busca: Busca) -> dict[str, Any]:
    """Versao enxuta de uma busca para o JSON de resultados."""
    corpo = busca.corpo or {}
    servicos = {
        s["servico"]: {
            "situacao": s["situacao"],
            "tempo_ms": s["tempo_ms"],
            "tentativas": s["tentativas"],
            "circuito": s["circuito"],
            "total": s["total"],
        }
        for s in corpo.get("servicos", [])
    }
    produtos: list[dict[str, Any]] = corpo.get("produtos", [])
    return {
        "termo": busca.termo,
        "t": round(busca.inicio_s, 3),
        "cliente_ms": round(busca.cliente_ms, 1),
        "backend_ms": corpo.get("tempo_ms"),
        "http": busca.http,
        "status": busca.status,
        "requisicao": corpo.get("requisicao"),
        "servicos": servicos,
        "total": corpo.get("total", 0),
        "comparaveis": sum(len(p["ofertas"]) > 1 for p in produtos),
        "erro": busca.erro,
    }


def resumir(valores: Sequence[float]) -> dict[str, float | int] | None:
    """Estatisticas descritivas (ms) com IC de 95% da media; ``None`` sem amostras."""
    if not valores:
        return None
    e = calcular_estatisticas(valores)
    return {
        "n": e.n,
        "media": round(e.media_ms, 1),
        "mediana": round(e.mediana_ms, 1),
        "desvio": round(e.desvio_ms, 1),
        "p95": round(e.p95_ms, 1),
        "min": round(e.minimo_ms, 1),
        "max": round(e.maximo_ms, 1),
        "ic95": round(e.ic95_ms, 1),
    }
