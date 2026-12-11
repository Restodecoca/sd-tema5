"""Registro de consultas e de mudancas do circuito.

Cada evento vai para a memoria (ultimos 1000), para um arquivo JSON Lines (se houver) e, se
houver um ``Destino`` (Postgres), para uma fila que um laco em segundo plano grava em lotes.
O banco e um extra: se ele cair, as buscas seguem normalmente e a fila guarda os eventos
(limitada) ate ele voltar.
"""

from __future__ import annotations

import asyncio
import json
import logging
import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from itertools import islice
from pathlib import Path
from typing import Any, Protocol

logger = logging.getLogger(__name__)

TAMANHO_LOTE = 200
INTERVALO_PURGA_S = 6 * 3600


class ErroDestino(Exception):
    """O armazenamento persistente nao conseguiu gravar ou ler."""


class Destino(Protocol):
    """Armazenamento persistente dos eventos; todo erro de acesso vira ``ErroDestino``."""

    async def gravar(self, eventos: list[dict[str, Any]]) -> None:
        """Grava os eventos; gravar de novo o mesmo evento nao duplica."""
        ...

    async def listar(
        self, limite: int, servico: str | None, apenas_falhas: bool
    ) -> list[dict[str, Any]]:
        """Eventos mais recentes primeiro."""
        ...

    async def verificar(self) -> None:
        """Levanta ``ErroDestino`` se o armazenamento nao estiver acessivel."""
        ...

    async def purgar(self, dias: int) -> None:
        """Apaga eventos com mais de ``dias`` dias."""
        ...

    async def fechar(self) -> None:
        """Libera as conexoes."""
        ...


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
    """Guarda os ultimos eventos, grava num arquivo e, opcionalmente, num ``Destino``."""

    def __init__(
        self,
        arquivo: Path | None = None,
        *,
        capacidade: int = 1000,
        relogio: Callable[[], str] = agora,
        destino: Destino | None = None,
        retencao_dias: int = 30,
        pendentes_max: int = 10_000,
        intervalo_s: float = 0.2,
        espera_maxima_s: float = 10.0,
    ) -> None:
        self._relogio = relogio
        self.inicio = relogio()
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
        self._destino = destino
        self._retencao_dias = retencao_dias
        self._pendentes_max = pendentes_max
        self._intervalo_s = intervalo_s
        self._espera_maxima_s = espera_maxima_s
        self._pendentes: deque[tuple[int, dict[str, Any]]] = deque()
        self._sequencia = 0
        self._gravados = 0
        self._perdidos = 0
        self._banco_ok: bool | None = None
        self._ultimo_erro: str | None = None
        self._purgado_em: float | None = None
        self._trava = asyncio.Lock()
        self._acordar = asyncio.Event()
        self._tarefa: asyncio.Task[None] | None = None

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
        if self._destino is not None:
            self._sequencia += 1
            self._pendentes.append((self._sequencia, evento))
            while len(self._pendentes) > self._pendentes_max:
                self._pendentes.popleft()  # com o banco fora por muito tempo, perde os mais antigos
                self._perdidos += 1
            self._acordar.set()
        if self._arquivo is None:
            return
        try:
            with self._arquivo.open("a", encoding="utf-8") as destino:
                destino.write(json.dumps(evento, ensure_ascii=False) + "\n")
        except OSError:
            logger.exception("nao foi possivel gravar o registro em %s", self._arquivo)

    # --- persistencia (so com Destino) ---------------------------------------------------------
    @property
    def tem_banco(self) -> bool:
        """Ha um armazenamento persistente configurado."""
        return self._destino is not None

    async def iniciar(self) -> None:
        """Liga o laco que grava no banco; sem ``Destino`` nao faz nada."""
        if self._destino is None or self._tarefa is not None:
            return
        self._trava, self._acordar = asyncio.Lock(), asyncio.Event()
        self._acordar.set()  # primeira volta: confere o banco, cria as tabelas e purga
        self._tarefa = asyncio.create_task(self._laco(), name="registro-banco")

    async def parar(self) -> None:
        """Encerra o laco, tenta gravar o que sobrou e fecha o banco."""
        if self._destino is None:
            return
        if self._tarefa is not None:
            self._tarefa.cancel()
            await asyncio.gather(self._tarefa, return_exceptions=True)
            self._tarefa = None
        await self.sincronizar(3.0)
        if self._pendentes:
            logger.warning(
                "%d eventos nao chegaram ao banco antes de encerrar", len(self._pendentes)
            )
        await self._destino.fechar()

    async def sincronizar(self, espera_s: float = 2.0) -> bool:
        """Grava agora o que esta na fila; ``False`` se o banco nao respondeu a tempo."""
        if self._destino is None:
            return True
        try:
            async with asyncio.timeout(espera_s):
                return await self._escoar(self._destino)
        except TimeoutError:
            return False

    async def listar(
        self,
        limite: int = 100,
        *,
        servico: str | None = None,
        apenas_falhas: bool = False,
        espera_s: float = 2.0,
    ) -> tuple[list[dict[str, Any]], str]:
        """Eventos mais recentes primeiro e a fonte (``postgres`` ou ``memoria``).

        Com o banco fora do ar cai para a memoria, que so tem o que ocorreu desde que o
        backend subiu.
        """
        if self._destino is not None:
            try:
                async with asyncio.timeout(espera_s):
                    await self._escoar(self._destino)  # inclui o que acabou de acontecer
                    return await self._destino.listar(limite, servico, apenas_falhas), "postgres"
            except (ErroDestino, TimeoutError) as exc:
                logger.warning(
                    "historico do banco indisponivel (%s); usando a memoria",
                    str(exc) or type(exc).__name__,
                )
        return self.eventos(limite, servico=servico, apenas_falhas=apenas_falhas), "memoria"

    async def situacao_do_banco(self, espera_s: float = 1.5) -> dict[str, Any]:
        """Estado do armazenamento persistente, conferido na hora."""
        if self._destino is None:
            return {"configurado": False}
        try:
            async with asyncio.timeout(espera_s):
                await self._destino.verificar()
            ok, erro = True, None
        except (ErroDestino, TimeoutError) as exc:
            ok, erro = False, str(exc) or type(exc).__name__
        return {
            "configurado": True,
            "ok": ok,
            "erro": erro,
            "pendentes": len(self._pendentes),
            "gravados": self._gravados,
            "perdidos": self._perdidos,
        }

    async def _escoar(self, destino: Destino) -> bool:
        """Grava a fila em lotes. So tira da fila o que o banco confirmou."""
        async with self._trava:
            while self._pendentes:
                lote = list(islice(self._pendentes, TAMANHO_LOTE))
                try:
                    await destino.gravar([evento for _, evento in lote])
                except ErroDestino as exc:
                    if self._banco_ok is not False:
                        logger.warning("banco fora do ar (%s); eventos ficam na fila", exc)
                    self._banco_ok, self._ultimo_erro = False, str(exc)
                    return False
                ultimo = lote[-1][0]
                while self._pendentes and self._pendentes[0][0] <= ultimo:
                    self._pendentes.popleft()
                self._gravados += len(lote)
                if self._banco_ok is False:
                    logger.info("banco voltou; registro em dia")
                self._banco_ok, self._ultimo_erro = True, None
            return True

    async def _laco(self) -> None:
        assert self._destino is not None
        espera = self._intervalo_s
        while True:
            try:
                await asyncio.wait_for(self._acordar.wait(), timeout=INTERVALO_PURGA_S)
            except TimeoutError:
                pass
            self._acordar.clear()
            await asyncio.sleep(self._intervalo_s)  # junta eventos proximos no mesmo lote
            if not await self._escoar(self._destino):
                await asyncio.sleep(espera)
                espera = min(espera * 2, self._espera_maxima_s)  # espera crescente, com teto
                self._acordar.set()
                continue
            espera = self._intervalo_s
            await self._purgar_se_preciso(self._destino)

    async def _purgar_se_preciso(self, destino: Destino) -> None:
        agora_s = time.monotonic()
        if self._purgado_em is not None and agora_s - self._purgado_em < INTERVALO_PURGA_S:
            return
        try:
            await destino.purgar(self._retencao_dias)
        except ErroDestino as exc:
            logger.warning("nao foi possivel limpar eventos antigos: %s", exc)
        else:
            self._purgado_em = agora_s
