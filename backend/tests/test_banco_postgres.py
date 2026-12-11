"""RegistroPostgres de verdade: roda quando ``TEST_DATABASE_URL`` esta definida."""

import asyncio
import os
import time
import uuid
from collections.abc import Awaitable, Callable, Generator
from typing import Any

import pytest

from backend.banco import RegistroPostgres
from backend.registro import ErroDestino, Registro


def _executar(banco: RegistroPostgres, roteiro: Callable[[], Awaitable[None]]) -> None:
    """Roda o roteiro e fecha o pool no mesmo laco de eventos em que ele foi aberto."""

    async def completo() -> None:
        try:
            await roteiro()
        finally:
            await banco.fechar()

    asyncio.run(completo())


def _consulta(servico: str, situacao: str, momento: str, requisicao: str) -> dict[str, Any]:
    return {
        "tipo": "consulta",
        "momento": momento,
        "requisicao": requisicao,
        "servico": servico,
        "termo": "dorflex",
        "situacao": situacao,
        "disponivel": situacao == "sucesso",
        "timeout": situacao == "timeout",
        "tempo_ms": 12.5,
        "tentativas": [{"numero": 1, "situacao": situacao, "tempo_ms": 12.5, "detalhe": None}],
        "circuito": "fechado",
    }


@pytest.fixture
def banco() -> Generator[RegistroPostgres]:
    dsn = os.environ.get("TEST_DATABASE_URL")
    if not dsn:
        pytest.skip("defina TEST_DATABASE_URL para testar o Postgres")
    import psycopg
    from psycopg import sql

    schema = f"teste_{uuid.uuid4().hex[:10]}"
    destino = RegistroPostgres(dsn, schema, espera_s=5)
    try:
        yield destino
    finally:
        with psycopg.connect(dsn, autocommit=True) as conexao:
            conexao.execute(
                sql.SQL("DROP SCHEMA IF EXISTS {} CASCADE").format(sql.Identifier(schema))
            )


def test_grava_e_lista_no_formato_do_registro_em_memoria(banco: RegistroPostgres) -> None:
    async def roteiro() -> None:
        antigo = _consulta("a", "sucesso", "2026-12-11T10:00:00.000+00:00", "r1")
        falha = _consulta("b", "timeout", "2026-12-11T10:00:01.000+00:00", "r2")
        circuito = {
            "tipo": "circuito",
            "momento": "2026-12-11T10:00:02.000+00:00",
            "servico": "b",
            "de": "fechado",
            "para": "aberto",
            "motivo": "5 falhas seguidas",
        }
        await banco.gravar([antigo, falha, circuito])
        assert await banco.listar(10, None, False) == [circuito, falha, antigo]
        assert await banco.listar(10, "a", False) == [antigo]
        assert await banco.listar(10, None, True) == [circuito, falha]
        assert await banco.listar(1, None, False) == [circuito]

    _executar(banco, roteiro)


def test_regravar_o_mesmo_evento_nao_duplica(banco: RegistroPostgres) -> None:
    async def roteiro() -> None:
        evento = _consulta("a", "sucesso", "2026-12-11T10:00:00.000+00:00", "r1")
        await banco.gravar([evento])
        await banco.gravar([evento])
        assert len(await banco.listar(10, None, False)) == 1

    _executar(banco, roteiro)


def test_purgar_remove_so_os_antigos(banco: RegistroPostgres) -> None:
    async def roteiro() -> None:
        velho = _consulta("a", "sucesso", "2020-01-01T00:00:00.000+00:00", "r1")
        recente = _consulta("a", "sucesso", "2999-01-01T00:00:00.000+00:00", "r2")
        await banco.gravar([velho, recente])
        await banco.purgar(30)
        assert await banco.listar(10, None, False) == [recente]

    _executar(banco, roteiro)


def test_registro_completo_sobre_o_banco(banco: RegistroPostgres) -> None:
    async def roteiro() -> None:
        registro = Registro(destino=banco, intervalo_s=0.01)
        await registro.iniciar()
        registro.circuito("a", "fechado", "aberto", "teste")
        eventos, fonte = await registro.listar()
        assert (fonte, eventos[0]["para"]) == ("postgres", "aberto")
        assert (await registro.situacao_do_banco())["ok"] is True
        await registro.parar()

    _executar(banco, roteiro)


def test_banco_inacessivel_vira_erro_rapido_sem_travar() -> None:
    destino = RegistroPostgres("postgresql://x:y@127.0.0.1:1/z", espera_s=1)

    async def roteiro() -> None:
        inicio = time.monotonic()
        with pytest.raises(ErroDestino):
            await destino.gravar([_consulta("a", "sucesso", "2026-12-11T10:00:00.000+00:00", "r")])
        with pytest.raises(ErroDestino):
            await destino.verificar()
        assert time.monotonic() - inicio < 6
        await destino.fechar()

    asyncio.run(roteiro())


def test_schema_invalido_e_recusado() -> None:
    with pytest.raises(ValueError):
        RegistroPostgres("postgresql://x@h/d", "nome; DROP SCHEMA public")
