"""API REST/JSON de um servico de farmacia.

    GET  /api/produtos?nome=dorflex&limite=20   busca (sujeita as falhas simuladas)
    GET  /api/produtos/{sku}/historico          mudancas de preco (idem)
    GET  /api/saude                             situacao e totais (idem)
    GET  /api/vivo                              o processo esta de pe (nunca simulado)
    GET  /api/admin/falhas                      configuracao de falhas
    PUT  /api/admin/falhas                      ativa atraso, indisponibilidade ou recuperacao
    POST /api/admin/coletar                     antecipa um ciclo de coleta

Toda resposta traz ``servico`` e ``status`` (``sucesso`` ou ``erro``).
"""

from __future__ import annotations

import asyncio
import hmac
import logging
from collections.abc import Awaitable, Callable
from typing import Annotated, Any

from fastapi import APIRouter, Depends, FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from pydantic import BaseModel, ConfigDict, Field
from starlette.exceptions import HTTPException

from pipelines.vtex.agendador import Agendador
from pipelines.vtex.falhas import Modo, SimuladorFalhas
from pipelines.vtex.repositorio import Repositorio

logger = logging.getLogger(__name__)

LIMITE_MAXIMO_CONSULTA = 200
_LOCAIS = ("127.0.0.1", "::1")

Dormir = Callable[[float], Awaitable[object]]


class PedidoFalha(BaseModel):
    """Corpo de ``PUT /api/admin/falhas``."""

    model_config = ConfigDict(extra="forbid")

    modo: Modo
    atraso_ms: float = Field(default=0.0, ge=0, le=60_000)
    falhas: int = Field(default=0, ge=0, le=1000)
    duracao_s: float | None = Field(default=None, gt=0, le=3600)


class _Servico:
    def __init__(
        self,
        nome: str,
        banco: Repositorio,
        agendador: Agendador | None,
        falhas: SimuladorFalhas,
        admin_token: str | None,
        dormir: Dormir,
    ) -> None:
        self.nome = nome
        self._banco = banco
        self._agendador = agendador
        self._falhas = falhas
        self._token = admin_token
        self._dormir = dormir

    def responder(self, **dados: Any) -> dict[str, Any]:
        return {"servico": self.nome, "status": "sucesso", **dados}

    def erro(self, codigo: int, mensagem: str) -> JSONResponse:
        corpo = {"servico": self.nome, "status": "erro", "erro": mensagem}
        return JSONResponse(corpo, status_code=codigo)

    # --- dependencias ----------------------------------------------------------
    async def simular_falhas(self) -> None:
        efeito = self._falhas.aplicar()
        if efeito.atraso_s:
            await self._dormir(efeito.atraso_s)
        if efeito.indisponivel:
            raise HTTPException(503, "servico indisponivel (falha simulada)")

    def exigir_admin(
        self, request: Request, x_admin_token: Annotated[str | None, Header()] = None
    ) -> None:
        if self._token:
            recebido = (x_admin_token or "").encode()
            if not hmac.compare_digest(recebido, self._token.encode()):
                raise HTTPException(401, "token de administracao ausente ou incorreto")
        elif request.client is None or request.client.host not in _LOCAIS:
            raise HTTPException(403, "defina ADMIN_TOKEN para administrar pela rede")

    # --- rotas -----------------------------------------------------------------
    def produtos(
        self,
        nome: Annotated[str, Query(min_length=1, max_length=200)],
        limite: Annotated[int, Query(ge=1, le=LIMITE_MAXIMO_CONSULTA)] = 20,
    ) -> dict[str, Any]:
        itens: list[dict[str, Any]] = []
        for item in self._banco.buscar(nome, limite):
            centavos = item["preco_centavos"]
            itens.append({**item, "preco": None if centavos is None else centavos / 100})
        return self.responder(consulta=nome, resultados=itens)

    def historico(self, sku: str) -> dict[str, Any]:
        return self.responder(sku=sku, precos=self._banco.historico(sku))

    def saude(self) -> dict[str, Any]:
        dados = self._banco.contagens()
        if self._agendador is not None:
            dados["ciclo_em_andamento"] = self._agendador.em_andamento
        return self.responder(**dados)

    def vivo(self) -> dict[str, Any]:
        return self.responder()

    def estado_falhas(self) -> dict[str, Any]:
        return self.responder(falha=self._falhas.estado())

    def configurar_falhas(self, pedido: PedidoFalha) -> dict[str, Any]:
        try:
            self._falhas.configurar(
                pedido.modo,
                atraso_ms=pedido.atraso_ms,
                falhas=pedido.falhas,
                duracao_s=pedido.duracao_s,
            )
        except ValueError as exc:
            raise HTTPException(422, str(exc)) from exc
        logger.warning("falha simulada configurada: %s", pedido.model_dump(exclude_defaults=True))
        return self.estado_falhas()

    def coletar(self) -> dict[str, Any]:
        if self._agendador is None:
            raise HTTPException(409, "servico iniciado sem coleta")
        return self.responder(iniciado=self._agendador.disparar())


def criar_app(
    nome: str,
    banco: Repositorio,
    *,
    agendador: Agendador | None = None,
    falhas: SimuladorFalhas | None = None,
    admin_token: str | None = None,
    dormir: Dormir = asyncio.sleep,
) -> FastAPI:
    """Monta a aplicacao do servico ``nome`` sobre o repositorio da loja."""
    servico = _Servico(nome, banco, agendador, falhas or SimuladorFalhas(), admin_token, dormir)
    app = FastAPI(title=f"Farmacia {nome}", version="2.0")

    publicas = APIRouter(prefix="/api", dependencies=[Depends(servico.simular_falhas)])
    publicas.add_api_route("/produtos", servico.produtos, methods=["GET"])
    publicas.add_api_route("/produtos/{sku}/historico", servico.historico, methods=["GET"])
    publicas.add_api_route("/saude", servico.saude, methods=["GET"])

    admin = APIRouter(prefix="/api/admin", dependencies=[Depends(servico.exigir_admin)])
    admin.add_api_route("/falhas", servico.estado_falhas, methods=["GET"])
    admin.add_api_route("/falhas", servico.configurar_falhas, methods=["PUT"])
    admin.add_api_route("/coletar", servico.coletar, methods=["POST"])

    app.add_api_route("/api/vivo", servico.vivo, methods=["GET"])
    app.include_router(publicas)
    app.include_router(admin)

    def erro_http(_request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, HTTPException)
        return servico.erro(exc.status_code, str(exc.detail))

    def erro_validacao(_request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, RequestValidationError)
        partes = (f"{'.'.join(map(str, e['loc'][1:]))}: {e['msg']}" for e in exc.errors())
        return servico.erro(422, "; ".join(partes))

    def erro_interno(_request: Request, exc: Exception) -> JSONResponse:
        logger.error("erro ao processar requisicao", exc_info=exc)
        return servico.erro(500, "erro interno")

    app.add_exception_handler(HTTPException, erro_http)
    app.add_exception_handler(RequestValidationError, erro_validacao)
    app.add_exception_handler(Exception, erro_interno)
    return app
