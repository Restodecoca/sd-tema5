"""API REST/JSON consumida pelo frontend.

    GET  /api/busca?nome=dorflex&limite=30   consulta as farmacias em paralelo e consolida
    GET  /api/servicos                       circuito e disponibilidade de cada servico
    GET  /api/registros                      consultas, tentativas e mudancas do circuito
    GET  /api/saude                          o backend e o estado do registro no banco
    GET  /api/servicos/{id}/falhas           falha simulada configurada no servico
    PUT  /api/servicos/{id}/falhas           ativa ou desativa a falha (repassado ao servico)
    GET  /api/vivo                           o backend esta de pe

``status`` da busca: ``completo``, ``parcial`` (alguma farmacia falhou) ou ``indisponivel``
(todas falharam, com HTTP 503). Em ``servicos`` vem a situacao de cada uma.
"""

from __future__ import annotations

import asyncio
import hmac
import logging
import time
import uuid
from collections.abc import AsyncGenerator, Callable
from contextlib import asynccontextmanager
from typing import Annotated, Any

import httpx2
from fastapi import Body, Depends, FastAPI, Header, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from backend.config import Politica, Servico
from backend.consolidacao import consolidar
from backend.consulta import ClienteServico, Dormir, Resultado
from backend.registro import Registro

logger = logging.getLogger(__name__)

_LOCAIS = ("127.0.0.1", "::1")


class _Backend:
    def __init__(
        self,
        clientes: list[ClienteServico],
        http: httpx2.AsyncClient,
        registro: Registro,
        politica: Politica,
        admin_token: str | None,
        limite_por_servico: int,
    ) -> None:
        self._clientes = {cliente.servico.id: cliente for cliente in clientes}
        self._http = http
        self._registro = registro
        self._politica = politica
        self._token = admin_token
        self._limite_por_servico = limite_por_servico

    async def buscar(
        self,
        nome: Annotated[str, Query(min_length=1, max_length=200)],
        limite: Annotated[int, Query(ge=1, le=200)] = 30,
    ) -> JSONResponse:
        inicio = time.perf_counter()
        requisicao = uuid.uuid4().hex[:12]
        resultados = await asyncio.gather(
            *(
                cliente.buscar(nome, self._limite_por_servico, requisicao)
                for cliente in self._clientes.values()
            )
        )
        sucessos = sum(r.situacao == "sucesso" for r in resultados)
        if sucessos == len(resultados):
            status = "completo"
        else:
            status = "parcial" if sucessos else "indisponivel"
        produtos = consolidar(resultados)
        corpo = {
            "status": status,
            "consulta": nome,
            "requisicao": requisicao,
            "tempo_ms": round((time.perf_counter() - inicio) * 1000, 1),
            "servicos": [_situacao(r) for r in resultados],
            "total": len(produtos),
            "produtos": produtos[:limite],
        }
        return JSONResponse(corpo, status_code=200 if sucessos else 503)

    def servicos(self) -> dict[str, Any]:
        lista: list[dict[str, Any]] = []
        for cliente in self._clientes.values():
            espera = cliente.circuito.nova_tentativa_em()
            lista.append(
                {
                    "servico": cliente.servico.id,
                    "farmacia": cliente.servico.nome,
                    "url": cliente.servico.url,
                    "circuito": cliente.circuito.estado,
                    "falhas_seguidas": cliente.circuito.falhas_seguidas,
                    "nova_tentativa_em_s": None if espera is None else round(espera, 1),
                    **self._registro.estatisticas(cliente.servico.id),
                }
            )
        politica = {
            "timeout_s": self._politica.timeout_s,
            "tentativas": self._politica.tentativas,
            "intervalo_s": self._politica.intervalo_s,
            "limite_falhas": self._politica.limite_falhas,
            "tempo_aberto_s": self._politica.tempo_aberto_s,
        }
        return {
            "status": "sucesso",
            "desde": self._registro.inicio,
            "politica": politica,
            "servicos": lista,
        }

    async def registros(
        self,
        limite: Annotated[int, Query(ge=1, le=1000)] = 100,
        servico: str | None = None,
        apenas_falhas: bool = False,
    ) -> dict[str, Any]:
        eventos, fonte = await self._registro.listar(
            limite, servico=servico, apenas_falhas=apenas_falhas
        )
        corpo: dict[str, Any] = {"status": "sucesso", "fonte": fonte, "eventos": eventos}
        if fonte == "memoria" and self._registro.tem_banco:
            corpo["aviso"] = "banco indisponivel: so ha eventos desde que o backend subiu"
        return corpo

    async def saude(self) -> dict[str, Any]:
        """O backend responde mesmo com o banco fora; o estado do banco vai no corpo."""
        return {"status": "sucesso", "banco": await self._registro.situacao_do_banco()}

    def exigir_admin(
        self, request: Request, x_admin_token: Annotated[str | None, Header()] = None
    ) -> None:
        if self._token:
            recebido = (x_admin_token or "").encode()
            if not hmac.compare_digest(recebido, self._token.encode()):
                raise HTTPException(401, "token de administracao ausente ou incorreto")
        elif request.client is None or request.client.host not in _LOCAIS:
            raise HTTPException(403, "defina ADMIN_TOKEN para administrar pela rede")

    async def ver_falhas(self, identificador: str) -> JSONResponse:
        return await self._repassar("GET", self._servico(identificador))

    async def configurar_falhas(
        self, identificador: str, pedido: Annotated[dict[str, Any], Body()]
    ) -> JSONResponse:
        return await self._repassar("PUT", self._servico(identificador), pedido)

    def vivo(self) -> dict[str, Any]:
        return {"status": "sucesso"}

    def _servico(self, identificador: str) -> Servico:
        cliente = self._clientes.get(identificador)
        if cliente is None:
            raise HTTPException(404, f"servico desconhecido: {identificador}")
        return cliente.servico

    async def _repassar(
        self, metodo: str, servico: Servico, corpo: dict[str, Any] | None = None
    ) -> JSONResponse:
        """Leva o pedido de administracao ao servico, fora do Circuit Breaker."""
        cabecalhos = {"X-Admin-Token": self._token} if self._token else {}
        try:
            async with asyncio.timeout(self._politica.timeout_s):
                resposta = await self._http.request(
                    metodo, f"{servico.url}/api/admin/falhas", json=corpo, headers=cabecalhos
                )
            return JSONResponse(resposta.json(), status_code=resposta.status_code)
        except (TimeoutError, httpx2.HTTPError, ValueError) as exc:
            raise HTTPException(502, f"{servico.nome} nao respondeu") from exc


def _situacao(resultado: Resultado) -> dict[str, Any]:
    return {
        "servico": resultado.servico.id,
        "farmacia": resultado.servico.nome,
        "status": "sucesso" if resultado.situacao == "sucesso" else "erro",
        "situacao": resultado.situacao,
        "erro": resultado.detalhe,
        "tempo_ms": resultado.tempo_ms,
        "tentativas": len(resultado.tentativas),
        "circuito": resultado.circuito,
        "total": len(resultado.itens),
    }


def criar_app(
    servicos: tuple[Servico, ...],
    politica: Politica | None = None,
    *,
    registro: Registro | None = None,
    admin_token: str | None = None,
    limite_por_servico: int = 100,
    transporte: httpx2.AsyncBaseTransport | None = None,
    relogio: Callable[[], float] = time.monotonic,
    dormir: Dormir = asyncio.sleep,
) -> FastAPI:
    """Monta o backend sobre os servicos informados."""
    politica = politica or Politica()
    registro = registro or Registro()
    # trust_env=False: um proxy do sistema nao deve se meter entre o backend e os servicos.
    # O limite padrao do cliente (100 conexoes no total) faz buscas simultaneas esperarem numa fila
    # que conta dentro do timeout: o backend passaria a culpar servicos saudaveis. Com o limite
    # acima da carga esperada, o timeout mede so a espera pelo servico.
    limites = httpx2.Limits(max_connections=1000, max_keepalive_connections=100)
    http = httpx2.AsyncClient(
        transport=transporte, trust_env=False, timeout=politica.timeout_s, limits=limites
    )
    clientes = [
        ClienteServico(s, politica, http, registro, relogio=relogio, dormir=dormir)
        for s in servicos
    ]
    backend = _Backend(clientes, http, registro, politica, admin_token, limite_por_servico)

    @asynccontextmanager
    async def ciclo_de_vida(_app: FastAPI) -> AsyncGenerator[None]:
        await registro.iniciar()
        try:
            async with http:
                yield
        finally:
            await registro.parar()

    app = FastAPI(title="Comparador de precos de farmacias", version="2.0", lifespan=ciclo_de_vida)
    admin = [Depends(backend.exigir_admin)]
    app.add_api_route("/api/busca", backend.buscar, methods=["GET"])
    app.add_api_route("/api/servicos", backend.servicos, methods=["GET"])
    app.add_api_route("/api/registros", backend.registros, methods=["GET"])
    caminho = "/api/servicos/{identificador}/falhas"
    app.add_api_route(caminho, backend.ver_falhas, methods=["GET"], dependencies=admin)
    app.add_api_route(caminho, backend.configurar_falhas, methods=["PUT"], dependencies=admin)
    app.add_api_route("/api/saude", backend.saude, methods=["GET"])
    app.add_api_route("/api/vivo", backend.vivo, methods=["GET"])

    def erro_http(_request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, HTTPException)
        return _erro(exc.status_code, str(exc.detail))

    def erro_validacao(_request: Request, exc: Exception) -> JSONResponse:
        assert isinstance(exc, RequestValidationError)
        partes = (f"{'.'.join(map(str, e['loc'][1:]))}: {e['msg']}" for e in exc.errors())
        return _erro(422, "; ".join(partes))

    def erro_interno(_request: Request, exc: Exception) -> JSONResponse:
        logger.error("erro ao processar requisicao", exc_info=exc)
        return _erro(500, "erro interno")

    app.add_exception_handler(HTTPException, erro_http)
    app.add_exception_handler(RequestValidationError, erro_validacao)
    app.add_exception_handler(Exception, erro_interno)
    return app


def _erro(codigo: int, mensagem: str) -> JSONResponse:
    return JSONResponse({"status": "erro", "erro": mensagem}, status_code=codigo)
