"""Cache Redis em volta de qualquer ``Repositorio``.

Leituras (``buscar``, ``historico``, ``contagens``) sao guardadas por ``ttl_s``. Toda escrita
que muda dados incrementa uma **versao** da loja, que faz parte das chaves: entradas antigas
ficam inacessiveis na hora e expiram sozinhas. Se o Redis cair, o servico segue direto no
banco (o cache e so aceleracao).
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
from typing import Any, Protocol

from pipelines.vtex.modelos import ProdutoColetado
from pipelines.vtex.repositorio import Repositorio

logger = logging.getLogger(__name__)


class RedisLike(Protocol):
    """Subconjunto do cliente ``redis.Redis`` (``decode_responses=True``) que usamos."""

    def get(self, name: str) -> str | None:
        """Le uma chave."""
        ...

    def setex(self, name: str, time: int, value: str) -> object:
        """Grava com expiracao em segundos."""
        ...

    def incr(self, name: str) -> int:
        """Incrementa um contador."""
        ...


class RepositorioComCache:
    """Decorator: mesmo contrato de ``Repositorio``, com leituras em cache."""

    def __init__(self, base: Repositorio, redis: RedisLike, loja: str, ttl_s: int = 300) -> None:
        self._base = base
        self._redis = redis
        self._loja = loja
        self._ttl_s = ttl_s
        self._lock = threading.Lock()
        self._acertos = 0
        self._faltas = 0

    # --- leituras com cache -------------------------------------------------
    def buscar(self, termo: str, limite: int = 20) -> list[dict[str, Any]]:
        """Busca por termo, com cache."""
        digest = hashlib.sha256(termo.strip().casefold().encode()).hexdigest()[:24]
        resultado: list[dict[str, Any]] = self._com_cache(
            f"buscar:{limite}:{digest}", lambda: self._base.buscar(termo, limite)
        )
        return resultado

    def historico(self, sku: str) -> list[dict[str, Any]]:
        """Historico de precos de um SKU, com cache."""
        resultado: list[dict[str, Any]] = self._com_cache(
            f"historico:{sku}", lambda: self._base.historico(sku)
        )
        return resultado

    def contagens(self) -> dict[str, Any]:
        """Totais (cache curto) mais os contadores do proprio cache."""
        dados: dict[str, Any] = self._com_cache(
            "contagens", self._base.contagens, ttl_s=min(self._ttl_s, 15)
        )
        with self._lock:
            return {**dados, "cache": {"acertos": self._acertos, "faltas": self._faltas}}

    # --- escritas: passam direto e invalidam -------------------------------
    def salvar_produto(self, produto: ProdutoColetado, quando: str | None = None) -> bool:
        """Grava e, se houve preco novo, invalida o cache da loja."""
        novo = self._base.salvar_produto(produto, quando)
        if novo:
            self._invalidar()
        return novo

    def registrar_erro(self, url: str, erro: str) -> None:
        """Grava o erro e invalida os totais."""
        self._base.registrar_erro(url, erro)
        self._invalidar()

    def registrar_ciclo(self, inicio: str, resumo: str) -> None:
        """Grava o ciclo e invalida os totais."""
        self._base.registrar_ciclo(inicio, resumo)
        self._invalidar()

    def urls_recentes(self, ttl_horas: float) -> set[str]:
        """Sem cache: precisa refletir o banco no momento."""
        return self._base.urls_recentes(ttl_horas)

    def fechar(self) -> None:
        """Fecha o repositorio de baixo."""
        self._base.fechar()

    # --- internos -------------------------------------------------------------
    def _chave(self, sufixo: str, versao: str) -> str:
        return f"pipeline:{self._loja}:v{versao}:{sufixo}"

    def _versao(self) -> str:
        return self._redis.get(f"pipeline:{self._loja}:versao") or "0"

    def _invalidar(self) -> None:
        try:
            self._redis.incr(f"pipeline:{self._loja}:versao")
        except Exception:  # noqa: BLE001 - cache fora do ar nao pode derrubar a coleta
            logger.warning("redis indisponivel: nao foi possivel invalidar o cache")

    def _com_cache(self, sufixo: str, carregar: Any, ttl_s: int | None = None) -> Any:
        chave: str | None = None
        try:
            chave = self._chave(sufixo, self._versao())
            bruto = self._redis.get(chave)
            if bruto is not None:
                with self._lock:
                    self._acertos += 1
                return json.loads(bruto)
        except Exception:  # noqa: BLE001 - qualquer falha do Redis vira "sem cache"
            logger.warning("redis indisponivel: lendo direto do banco")
            chave = None
        valor = carregar()
        with self._lock:
            self._faltas += 1
        if chave is not None:
            try:
                self._redis.setex(chave, ttl_s or self._ttl_s, json.dumps(valor))
            except Exception:  # noqa: BLE001
                logger.warning("redis indisponivel: resultado nao foi guardado")
        return valor
