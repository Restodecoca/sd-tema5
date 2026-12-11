"""Agenda os ciclos de coleta em uma thread propria."""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from pipelines.vtex.modelos import ResumoCiclo

logger = logging.getLogger(__name__)

Ciclo = Callable[[], ResumoCiclo]


class Agendador:
    """Executa ``ciclo`` periodicamente em uma thread; ciclos nunca se sobrepoem."""

    def __init__(self, ciclo: Ciclo, intervalo_s: float) -> None:
        self._ciclo = ciclo
        self._intervalo_s = intervalo_s
        self._parar = threading.Event()
        self._acordar = threading.Event()
        self._rodando = threading.Lock()
        self._thread = threading.Thread(target=self._laco, name="agendador", daemon=True)
        self.ultimo_resumo: ResumoCiclo | None = None

    def iniciar(self) -> None:
        """Comeca o laco (o primeiro ciclo roda imediatamente)."""
        self._thread.start()

    def parar(self) -> None:
        """Pede parada e espera a thread terminar o ciclo corrente."""
        self._parar.set()
        self._acordar.set()
        if self._thread.is_alive():
            self._thread.join(timeout=5.0)

    def disparar(self) -> bool:
        """Antecipa o proximo ciclo. Devolve ``False`` se ja ha um em andamento."""
        if self._rodando.locked():
            return False
        self._acordar.set()
        return True

    @property
    def em_andamento(self) -> bool:
        """Indica se um ciclo esta rodando agora."""
        return self._rodando.locked()

    def _laco(self) -> None:
        while not self._parar.is_set():
            with self._rodando:
                try:
                    self.ultimo_resumo = self._ciclo()
                except Exception:
                    logger.exception("ciclo falhou")
            self._acordar.wait(self._intervalo_s)
            self._acordar.clear()
