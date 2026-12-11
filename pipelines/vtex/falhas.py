"""Simulacao controlada de falhas: atraso, indisponibilidade, erros intermitentes e recuperacao."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any, Literal, TypeAlias

Modo: TypeAlias = Literal["normal", "atraso", "indisponivel", "intermitente"]


@dataclass(frozen=True, slots=True)
class Efeito:
    """O que fazer com a requisicao corrente."""

    atraso_s: float = 0.0
    indisponivel: bool = False


class SimuladorFalhas:
    """Estado das falhas de um servico; seguro entre threads e guardado so em memoria."""

    def __init__(self, relogio: Callable[[], float] = time.monotonic) -> None:
        self._relogio = relogio
        self._lock = threading.Lock()
        self._modo: Modo = "normal"
        self._atraso_ms = 0.0
        self._restantes = 0
        self._expira_em: float | None = None

    def configurar(
        self,
        modo: Modo,
        *,
        atraso_ms: float = 0.0,
        falhas: int = 0,
        duracao_s: float | None = None,
    ) -> None:
        """Ativa um modo. Com ``duracao_s`` o servico volta ao normal sozinho depois do prazo.

        ``atraso`` exige ``atraso_ms``; ``intermitente`` falha as proximas ``falhas``
        requisicoes e entao se recupera.
        """
        if modo == "atraso" and atraso_ms <= 0:
            raise ValueError("o modo 'atraso' exige atraso_ms maior que zero")
        if modo == "intermitente" and falhas < 1:
            raise ValueError("o modo 'intermitente' exige falhas maior que zero")
        with self._lock:
            self._modo = modo
            self._atraso_ms = atraso_ms if modo == "atraso" else 0.0
            self._restantes = falhas if modo == "intermitente" else 0
            usa_prazo = duracao_s is not None and modo != "normal"
            self._expira_em = self._relogio() + duracao_s if usa_prazo and duracao_s else None

    def aplicar(self) -> Efeito:
        """Decide o efeito sobre uma requisicao (consome uma falha no modo intermitente)."""
        with self._lock:
            self._expirar()
            if self._modo == "atraso":
                return Efeito(atraso_s=self._atraso_ms / 1000.0)
            if self._modo == "indisponivel":
                return Efeito(indisponivel=True)
            if self._modo == "intermitente":
                self._restantes -= 1
                if self._restantes <= 0:
                    self._normalizar()
                return Efeito(indisponivel=True)
            return Efeito()

    def estado(self) -> dict[str, Any]:
        """Configuracao atual, para o painel de falhas."""
        with self._lock:
            self._expirar()
            restante = None
            if self._expira_em is not None:
                restante = round(self._expira_em - self._relogio(), 1)
            return {
                "modo": self._modo,
                "atraso_ms": self._atraso_ms,
                "falhas_restantes": self._restantes,
                "expira_em_s": restante,
            }

    def _expirar(self) -> None:
        if self._expira_em is not None and self._relogio() >= self._expira_em:
            self._normalizar()

    def _normalizar(self) -> None:
        self._modo = "normal"
        self._atraso_ms = 0.0
        self._restantes = 0
        self._expira_em = None
