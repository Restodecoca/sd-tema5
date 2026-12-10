"""Escolhe o armazenamento conforme a configuracao (SQLite local ou Postgres + Redis)."""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Any, cast

from pipelines.vtex.armazenamento import Armazenamento
from pipelines.vtex.coleta import SiteVtex
from pipelines.vtex.repositorio import Repositorio

logger = logging.getLogger(__name__)


def criar_repositorio(
    site: SiteVtex,
    *,
    database_url: str | None = None,
    caminho_sqlite: Path | str | None = None,
    redis_url: str | None = None,
    cache_ttl_s: int = 300,
    pool_maximo: int = 10,
) -> Repositorio:
    """Cria o repositorio da loja.

    - ``database_url`` (``postgresql://...``) usa Postgres, com o schema ``site.nome``;
    - sem ela, usa SQLite em ``caminho_sqlite`` (padrao: ``site.banco_padrao``);
    - ``redis_url`` acrescenta o cache Redis por cima de qualquer um dos dois.
    """
    base: Repositorio
    if database_url:
        from pipelines.vtex.postgres import ArmazenamentoPostgres

        base = ArmazenamentoPostgres(database_url, schema=site.nome, pool_maximo=pool_maximo)
        logger.info("armazenamento: PostgreSQL (schema %s)", site.nome)
    else:
        base = Armazenamento(caminho_sqlite or site.banco_padrao)
        logger.info("armazenamento: SQLite")
    if not redis_url:
        return base

    import redis

    from pipelines.vtex.cache import RedisLike, RepositorioComCache

    cliente: Any = redis.Redis.from_url(  # pyright: ignore[reportUnknownMemberType]
        redis_url, decode_responses=True, socket_timeout=1.0, socket_connect_timeout=1.0
    )
    logger.info("cache: Redis (ttl %ds)", cache_ttl_s)
    return RepositorioComCache(base, cast("RedisLike", cliente), site.nome, ttl_s=cache_ttl_s)
