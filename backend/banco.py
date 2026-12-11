"""Registro de falhas em PostgreSQL (schema proprio), com pool assincrono.

Toda falha de acesso (rede, autenticacao, tempo esgotado, banco fora do ar) vira
``ErroDestino``; quem chama decide o que fazer, e o backend segue sem o banco.
"""

from __future__ import annotations

import re
from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Any

import psycopg
from psycopg import sql
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb
from psycopg_pool import AsyncConnectionPool

from backend.registro import ErroDestino

_SCHEMA_VALIDO = re.compile(r"^[a-z_][a-z0-9_]{0,62}$")

_DDL = """
CREATE TABLE IF NOT EXISTS eventos (
    id BIGSERIAL PRIMARY KEY,
    chave TEXT NOT NULL UNIQUE,
    momento TIMESTAMPTZ NOT NULL,
    tipo TEXT NOT NULL,
    servico TEXT NOT NULL,
    requisicao TEXT,
    situacao TEXT,
    tempo_ms DOUBLE PRECISION,
    dados JSONB NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_eventos_momento ON eventos (momento DESC, id DESC);
CREATE INDEX IF NOT EXISTS idx_eventos_servico ON eventos (servico, momento DESC);
"""

_INSERIR = """
INSERT INTO eventos (chave, momento, tipo, servico, requisicao, situacao, tempo_ms, dados)
VALUES (%s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (chave) DO NOTHING
"""

_LISTAR = """
SELECT dados FROM eventos
WHERE (%(servico)s::text IS NULL OR servico = %(servico)s)
  AND (NOT %(falhas)s OR tipo = 'circuito' OR situacao <> 'sucesso')
ORDER BY momento DESC, id DESC
LIMIT %(limite)s
"""

# Erros que significam "o banco nao esta utilizavel agora".
_FALHAS_DE_ACESSO = (psycopg.Error, OSError, TimeoutError)


def _chave(evento: dict[str, Any]) -> str:
    """Identifica o evento: regravar o mesmo lote (apos uma falha no meio) nao duplica linhas."""
    return "|".join(
        str(evento.get(campo, ""))
        for campo in ("tipo", "momento", "servico", "requisicao", "de", "para")
    )


class RegistroPostgres:
    """Implementa ``backend.registro.Destino`` sobre PostgreSQL."""

    def __init__(
        self, dsn: str, schema: str = "backend", *, espera_s: float = 3.0, pool_maximo: int = 3
    ) -> None:
        if not _SCHEMA_VALIDO.match(schema):
            raise ValueError(f"nome de schema invalido: {schema!r}")
        self._schema = schema
        self._espera_s = espera_s
        self._pronto = False
        # ``open=False``: o backend sobe mesmo com o banco fora do ar; a conexao e feita no uso.
        self._pool: AsyncConnectionPool[Any] = AsyncConnectionPool(
            dsn,
            min_size=1,
            max_size=pool_maximo,
            open=False,
            timeout=espera_s,
            kwargs={
                "connect_timeout": max(1, round(espera_s)),
                "options": f"-c search_path={schema} -c timezone=UTC -c statement_timeout=5000",
                "row_factory": dict_row,
            },
        )
        self._aberto = False

    async def gravar(self, eventos: list[dict[str, Any]]) -> None:
        """Grava em lote, numa transacao."""
        linhas = [
            (
                _chave(e),
                e["momento"],
                e["tipo"],
                e["servico"],
                e.get("requisicao"),
                e.get("situacao"),
                e.get("tempo_ms"),
                Jsonb(e),
            )
            for e in eventos
        ]
        try:
            async with self._conexao() as conexao, conexao.cursor() as cursor:
                await cursor.executemany(_INSERIR, linhas)
        except _FALHAS_DE_ACESSO as exc:
            raise ErroDestino(_resumo(exc)) from exc

    async def listar(
        self, limite: int, servico: str | None, apenas_falhas: bool
    ) -> list[dict[str, Any]]:
        """Eventos mais recentes primeiro, no mesmo formato do registro em memoria."""
        try:
            async with self._conexao() as conexao:
                cursor = await conexao.execute(
                    _LISTAR, {"servico": servico, "falhas": apenas_falhas, "limite": limite}
                )
                return [linha["dados"] for linha in await cursor.fetchall()]
        except _FALHAS_DE_ACESSO as exc:
            raise ErroDestino(_resumo(exc)) from exc

    async def verificar(self) -> None:
        """Confere se o banco responde (e cria as tabelas na primeira vez)."""
        try:
            async with self._conexao() as conexao:
                await conexao.execute("SELECT 1")
        except _FALHAS_DE_ACESSO as exc:
            raise ErroDestino(_resumo(exc)) from exc

    async def purgar(self, dias: int) -> None:
        """Apaga eventos com mais de ``dias`` dias."""
        try:
            async with self._conexao() as conexao:
                await conexao.execute(
                    "DELETE FROM eventos WHERE momento < now() - make_interval(days => %s)",
                    (dias,),
                )
        except _FALHAS_DE_ACESSO as exc:
            raise ErroDestino(_resumo(exc)) from exc

    async def fechar(self) -> None:
        """Fecha o pool."""
        if self._aberto:
            self._aberto = False
            await self._pool.close()

    # --- internos ----------------------------------------------------------------------------
    @asynccontextmanager
    async def _conexao(self) -> AsyncGenerator[psycopg.AsyncConnection[Any]]:
        if not self._aberto:
            await self._pool.open(wait=False)
            self._aberto = True
        async with self._pool.connection() as conexao:
            if not self._pronto:
                # Numa transacao propria e confirmada antes de usar: um erro depois nao a desfaz.
                await self._criar_tabelas(conexao)
                await conexao.commit()
                self._pronto = True
            yield conexao

    async def _criar_tabelas(self, conexao: psycopg.AsyncConnection[Any]) -> None:
        # A trava evita que duas copias do backend criem as tabelas ao mesmo tempo.
        await conexao.execute("SELECT pg_advisory_xact_lock(hashtext(%s))", (self._schema,))
        await conexao.execute(
            sql.SQL("CREATE SCHEMA IF NOT EXISTS {}").format(sql.Identifier(self._schema))
        )
        await conexao.execute(_DDL)


def _resumo(exc: BaseException) -> str:
    texto = " ".join(str(exc).split()) or type(exc).__name__
    return texto[:200]
