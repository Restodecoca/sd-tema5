"""Chamada a um servico de farmacia com timeout, retry e Circuit Breaker."""

from __future__ import annotations

import asyncio
import time
from collections.abc import Awaitable, Callable
from dataclasses import dataclass, field
from typing import Any, Literal, TypeAlias

import httpx2
from pydantic import BaseModel, ValidationError

from backend.circuito import CircuitBreaker
from backend.config import Politica, Servico
from backend.registro import Registro

Situacao: TypeAlias = Literal[
    "sucesso",
    "timeout",
    "erro_conexao",
    "erro_http",
    "recusada",
    "resposta_invalida",
    "circuito_aberto",
]
# Falhas passageiras: vale tentar de novo. Resposta invalida e recusa (4xx do servico) se repetiriam.
TEMPORARIAS: frozenset[Situacao] = frozenset({"timeout", "erro_conexao", "erro_http"})

Dormir = Callable[[float], Awaitable[object]]


class Item(BaseModel):
    """Produto devolvido por um servico em ``GET /api/produtos``."""

    sku: str
    nome: str
    url: str
    marca: str | None = None
    gtin: str | None = None
    imagem: str | None = None
    preco_centavos: int | None = None
    disponivel: bool = False
    coletado_em: str | None = None


class _RespostaBusca(BaseModel):
    status: Literal["sucesso"]
    resultados: list[Item]


@dataclass(frozen=True, slots=True)
class Resposta:
    """Resultado de uma unica chamada HTTP."""

    situacao: Situacao
    detalhe: str | None = None
    itens: list[Item] = field(default_factory=list[Item])


@dataclass(frozen=True, slots=True)
class Resultado:
    """Resultado de um servico numa busca, ja com as novas tentativas."""

    servico: Servico
    situacao: Situacao
    tempo_ms: float
    tentativas: list[dict[str, Any]]
    circuito: str
    detalhe: str | None = None
    itens: list[Item] = field(default_factory=list[Item])


class ClienteServico:
    """Consulta um servico aplicando a politica de tolerancia a falhas."""

    def __init__(
        self,
        servico: Servico,
        politica: Politica,
        http: httpx2.AsyncClient,
        registro: Registro,
        *,
        relogio: Callable[[], float] = time.monotonic,
        dormir: Dormir = asyncio.sleep,
    ) -> None:
        self.servico = servico
        self._politica = politica
        self._http = http
        self._registro = registro
        self._dormir = dormir
        self.circuito = CircuitBreaker(
            politica.limite_falhas,
            politica.tempo_aberto_s,
            relogio=relogio,
            ao_mudar=lambda de, para, motivo: registro.circuito(servico.id, de, para, motivo),
        )

    async def buscar(self, termo: str, limite: int, requisicao: str) -> Resultado:
        """Busca ``termo`` no servico. Nunca levanta por falha do servico."""
        inicio = time.perf_counter()
        resposta = Resposta("circuito_aberto", "chamadas suspensas apos falhas seguidas")
        tentativas: list[dict[str, Any]] = []

        for numero in range(1, self._politica.tentativas + 1):
            if numero > 1:
                # Com o circuito aberto nao adianta esperar pela proxima tentativa.
                if resposta.situacao not in TEMPORARIAS or self.circuito.estado == "aberto":
                    break
                await self._dormir(self._politica.intervalo_antes(numero))
            permissao = self.circuito.permitir()
            if permissao is None:
                break
            try:
                comeco = time.perf_counter()
                resposta = await self._chamar(termo, limite)
                tentativas.append(
                    {
                        "numero": numero,
                        "situacao": resposta.situacao,
                        "tempo_ms": _ms_desde(comeco),
                        "detalhe": resposta.detalhe,
                    }
                )
                # Recusa (4xx do proprio servico) mostra que ele esta de pe: nao conta como falha.
                if resposta.situacao in ("sucesso", "recusada"):
                    self.circuito.sucesso(permissao)
                else:
                    self.circuito.falha(permissao)
            finally:
                self.circuito.descartar(permissao)

        resultado = Resultado(
            servico=self.servico,
            situacao=resposta.situacao,
            tempo_ms=_ms_desde(inicio),
            tentativas=tentativas,
            circuito=self.circuito.estado,
            detalhe=resposta.detalhe,
            itens=resposta.itens,
        )
        self._registro.consulta(
            self.servico.id,
            termo=termo,
            requisicao=requisicao,
            situacao=resultado.situacao,
            tempo_ms=resultado.tempo_ms,
            tentativas=tentativas,
            circuito=resultado.circuito,
        )
        return resultado

    async def _chamar(self, termo: str, limite: int) -> Resposta:
        prazo = self._politica.timeout_s
        try:
            # O prazo vale para a chamada inteira, nao para cada leitura do socket.
            async with asyncio.timeout(prazo):
                resposta = await self._http.get(
                    f"{self.servico.url}/api/produtos",
                    params={"nome": termo, "limite": limite},
                )
        except (TimeoutError, httpx2.TimeoutException):
            return Resposta("timeout", f"sem resposta em {prazo:g} s")
        except httpx2.HTTPError as exc:
            return Resposta("erro_conexao", f"{type(exc).__name__}: {exc}"[:200])

        codigo = resposta.status_code
        if codigo != 200:
            if codigo >= 500 or codigo == 429:
                return Resposta("erro_http", f"HTTP {codigo}{_mensagem(resposta)}")
            if _do_servico(resposta):
                return Resposta("recusada", f"HTTP {codigo}{_mensagem(resposta)}")
            # 4xx que nao veio do servico: o proxy na frente dele respondeu sozinho (por exemplo
            # 404 do Traefik com o conteiner parado). Para o backend, o servico esta fora do ar.
            return Resposta("erro_http", f"HTTP {codigo} do proxy, sem resposta do servico")
        try:
            corpo = _RespostaBusca.model_validate_json(resposta.content)
        except ValidationError:
            return Resposta("resposta_invalida", "corpo fora do formato esperado")
        return Resposta("sucesso", itens=corpo.resultados)


def _do_servico(resposta: httpx2.Response) -> bool:
    """O servico sempre responde a erros com ``{"servico": ..., "status": "erro", ...}``."""
    try:
        corpo: Any = resposta.json()
    except ValueError:
        return False
    return isinstance(corpo, dict) and "servico" in corpo and corpo.get("status") == "erro"


def _mensagem(resposta: httpx2.Response) -> str:
    try:
        corpo: Any = resposta.json()
        return f": {corpo['erro']}"[:200]
    except (ValueError, KeyError, TypeError):
        return ""


def _ms_desde(inicio: float) -> float:
    return round((time.perf_counter() - inicio) * 1000, 1)
