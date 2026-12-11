"""Registro de consultas e de mudancas do circuito, em memoria e em JSON Lines."""

from __future__ import annotations

import json
import logging
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

logger = logging.getLogger(__name__)


def agora() -> str:
    """Data e hora em UTC, ISO 8601."""
    return datetime.now(UTC).isoformat(timespec="milliseconds")


@dataclass(slots=True)
class Estatistica:
    """Totais de um servico desde que o backend subiu."""

    consultas: int = 0
    sucessos: int = 0
    timeouts: int = 0
    novas_tentativas: int = 0
    bloqueadas: int = 0
    tempo_total_ms: float = 0.0
    ultima_situacao: str | None = None
    ultima_em: str | None = None

    def como_dict(self) -> dict[str, Any]:
        """Totais prontos para a resposta da API."""
        chamadas = self.consultas - self.bloqueadas
        return {
            "consultas": self.consultas,
            "sucessos": self.sucessos,
            "falhas": self.consultas - self.sucessos,
            "timeouts": self.timeouts,
            "novas_tentativas": self.novas_tentativas,
            "bloqueadas_pelo_circuito": self.bloqueadas,
            "disponibilidade_pct": (
                round(100 * self.sucessos / self.consultas, 1) if self.consultas else None
            ),
            # Chamadas bloqueadas nao saem do backend e distorceriam a media.
            "tempo_medio_ms": round(self.tempo_total_ms / chamadas, 1) if chamadas else None,
            "ultima_situacao": self.ultima_situacao,
            "ultima_em": self.ultima_em,
        }


class Registro:
    """Guarda os ultimos eventos e, se houver arquivo, acrescenta cada um como uma linha."""

    def __init__(
        self,
        arquivo: Path | None = None,
        *,
        capacidade: int = 1000,
        relogio: Callable[[], str] = agora,
    ) -> None:
        self._relogio = relogio
        self._eventos: deque[dict[str, Any]] = deque(maxlen=capacidade)
        self._estatisticas: dict[str, Estatistica] = {}
        # Sem poder gravar, o backend segue so com o registro em memoria: o arquivo e um extra.
        self._arquivo = arquivo
        if arquivo is not None:
            try:
                arquivo.parent.mkdir(parents=True, exist_ok=True)
            except OSError:
                logger.exception("sem acesso a %s; o registro ficara so em memoria", arquivo.parent)
                self._arquivo = None

    def consulta(
        self,
        servico: str,
        *,
        termo: str,
        requisicao: str,
        situacao: str,
        tempo_ms: float,
        tentativas: list[dict[str, Any]],
        circuito: str,
    ) -> None:
        """Registra o resultado da consulta de uma busca a um servico."""
        momento = self._relogio()
        total = self._estatisticas.setdefault(servico, Estatistica())
        total.consultas += 1
        total.sucessos += situacao == "sucesso"
        total.timeouts += sum(t["situacao"] == "timeout" for t in tentativas)
        total.novas_tentativas += max(0, len(tentativas) - 1)
        total.bloqueadas += not tentativas
        total.tempo_total_ms += tempo_ms
        total.ultima_situacao = situacao
        total.ultima_em = momento
        self._gravar(
            {
                "tipo": "consulta",
                "momento": momento,
                "requisicao": requisicao,
                "servico": servico,
                "termo": termo,
                "situacao": situacao,
                "disponivel": situacao == "sucesso",
                "timeout": any(t["situacao"] == "timeout" for t in tentativas),
                "tempo_ms": tempo_ms,
                "tentativas": tentativas,
                "circuito": circuito,
            }
        )

    def circuito(self, servico: str, de: str, para: str, motivo: str) -> None:
        """Registra uma mudanca de estado do Circuit Breaker."""
        logger.warning("circuito de %s: %s -> %s (%s)", servico, de, para, motivo)
        self._gravar(
            {
                "tipo": "circuito",
                "momento": self._relogio(),
                "servico": servico,
                "de": de,
                "para": para,
                "motivo": motivo,
            }
        )

    def estatisticas(self, servico: str) -> dict[str, Any]:
        """Totais de um servico."""
        return self._estatisticas.get(servico, Estatistica()).como_dict()

    def eventos(
        self, limite: int = 100, *, servico: str | None = None, apenas_falhas: bool = False
    ) -> list[dict[str, Any]]:
        """Eventos mais recentes primeiro."""
        escolhidos: list[dict[str, Any]] = []
        for evento in reversed(self._eventos):
            if len(escolhidos) >= limite:
                break
            if servico is not None and evento["servico"] != servico:
                continue
            if apenas_falhas and evento.get("situacao") == "sucesso":
                continue
            escolhidos.append(evento)
        return escolhidos

    def _gravar(self, evento: dict[str, Any]) -> None:
        self._eventos.append(evento)
        if self._arquivo is None:
            return
        try:
            with self._arquivo.open("a", encoding="utf-8") as destino:
                destino.write(json.dumps(evento, ensure_ascii=False) + "\n")
        except OSError:
            logger.exception("nao foi possivel gravar o registro em %s", self._arquivo)
