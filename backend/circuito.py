"""Circuit Breaker de um servico.

    fechado     -- limite_falhas falhas seguidas -->   aberto
    aberto      -- passado tempo_aberto_s -->          meio_aberto (uma chamada de teste)
    meio_aberto -- teste com sucesso -->               fechado
    meio_aberto -- teste com falha -->                 aberto

Usado dentro de um unico laco asyncio: nenhum metodo cede o controle, entao nao ha trava.
"""

from __future__ import annotations

import time
from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal, TypeAlias

Estado: TypeAlias = Literal["fechado", "aberto", "meio_aberto"]


@dataclass(frozen=True, slots=True)
class Permissao:
    """Autorizacao para uma chamada; vale so enquanto o circuito nao mudar de estado."""

    geracao: int
    teste: bool


class CircuitBreaker:
    """Bloqueia as chamadas a um servico que esta falhando e testa a volta dele."""

    def __init__(
        self,
        limite_falhas: int,
        tempo_aberto_s: float,
        *,
        relogio: Callable[[], float] = time.monotonic,
        ao_mudar: Callable[[Estado, Estado, str], None] | None = None,
    ) -> None:
        self._limite = limite_falhas
        self._tempo_aberto = tempo_aberto_s
        self._relogio = relogio
        self._ao_mudar = ao_mudar
        self._estado: Estado = "fechado"
        self._geracao = 0
        self._falhas = 0
        self._aberto_em = 0.0
        self._testando = False

    @property
    def estado(self) -> Estado:
        """Estado atual; ``aberto`` so passa a ``meio_aberto`` quando chega uma chamada."""
        return self._estado

    @property
    def falhas_seguidas(self) -> int:
        """Falhas desde o ultimo sucesso."""
        return self._falhas

    def nova_tentativa_em(self) -> float | None:
        """Segundos que faltam para aceitar a chamada de teste (``None`` se nao esta aberto)."""
        if self._estado != "aberto":
            return None
        return max(0.0, self._tempo_aberto - (self._relogio() - self._aberto_em))

    def permitir(self) -> Permissao | None:
        """Decide se uma chamada pode ser feita agora."""
        if self._estado == "aberto":
            if self.nova_tentativa_em():
                return None
            self._mudar("meio_aberto", "tempo de espera encerrado")
        if self._estado == "meio_aberto":
            if self._testando:
                return None
            self._testando = True
            return Permissao(self._geracao, teste=True)
        return Permissao(self._geracao, teste=False)

    def sucesso(self, permissao: Permissao) -> None:
        """Registra que a chamada autorizada funcionou."""
        if permissao.geracao != self._geracao:
            return
        self._falhas = 0
        if self._estado == "meio_aberto":
            self._mudar("fechado", "servico voltou a responder")

    def falha(self, permissao: Permissao) -> None:
        """Registra que a chamada autorizada falhou."""
        if permissao.geracao != self._geracao:
            return
        self._falhas += 1
        if self._estado == "meio_aberto":
            self._abrir("chamada de teste falhou")
        elif self._falhas >= self._limite:
            self._abrir(f"{self._falhas} falhas seguidas")

    def descartar(self, permissao: Permissao) -> None:
        """Libera uma chamada de teste que terminou sem resultado (requisicao cancelada)."""
        if permissao.teste and permissao.geracao == self._geracao:
            self._testando = False

    def _abrir(self, motivo: str) -> None:
        self._aberto_em = self._relogio()
        self._mudar("aberto", motivo)

    def _mudar(self, novo: Estado, motivo: str) -> None:
        anterior, self._estado = self._estado, novo
        # Resultados de chamadas iniciadas antes da mudanca passam a ser ignorados.
        self._geracao += 1
        self._testando = False
        if self._ao_mudar is not None:
            self._ao_mudar(anterior, novo, motivo)
